"""Resolve academic AI execution dependencies."""

from sqlalchemy import select
from sqlalchemy.orm import (
    Session,
    sessionmaker,
)

from src.ai.configuration.resolver import (
    AIConfigurationResolver,
    AIPrivacyFilter,
)
from src.ai.exceptions import (
    AIConfigurationError,
    AIExecutionStepNotFoundError,
    AIExecutionStepStateError,
    AIPolicyViolationError,
)
from src.enums import (
    AIAgent,
    AIExecutionMode,
    AINode,
    AIProcessType,
)
from src.models.execution_step import ExecutionStep
from src.schemas.ai_execution import (
    AIGenerationCommand,
    AIPreparedGeneration,
)
from src.services.ai.model_call_service import (
    AIModelCallService,
)
from src.services.ai.routing_service import (
    AIRoutingService,
)


class AIExecutionService:
    def __init__(
        self,
        *,
        sessions: sessionmaker[Session],
        privacy_filter: AIPrivacyFilter,
    ):
        self._sessions = sessions

        self._privacy_filter = privacy_filter

    def prepare(
        self,
        command: AIGenerationCommand,
    ) -> AIPreparedGeneration:
        blocked_error = None

        prepared = None

        with self._sessions.begin() as db:
            step = self._get_step(
                db,
                command,
            )

            resolver = AIConfigurationResolver(
                db,
                privacy_filter=self._privacy_filter,
            )

            routing = AIRoutingService(db)

            agent = AIAgent(step.agent)

            node = AINode(step.node)

            execution = resolver.profiles.get_execution(
                step.execution_id
            )

            process_type = AIProcessType(
                execution.process_type
            )

            profile = resolver.profiles.bind_execution(
                execution_id=step.execution_id,
                agent=agent,
                node=node,
                priority=command.priority,
            )

            configuration = (
                resolver.configurations.resolve_published(
                    profile.configuration_id,
                    require_enabled=False,
                )
            )

            policy = resolver.policies.latest_approved(
                process_type
            )

            if policy is None:
                raise AIPolicyViolationError(
                    "No existe una política institucional aprobada."
                )

            try:
                with db.begin_nested():
                    resolved = resolver.resolve_execution(
                        execution_id=step.execution_id,
                        agent=agent,
                        node=node,
                        requested_fields=command.requested_fields,
                        priority=command.priority,
                    )

                    if resolved.authorization.policy_id != policy.id:
                        raise AIPolicyViolationError(
                            "La política cambió durante la preparación."
                        )

                    request = resolver.prepare_request(
                        resolved=resolved,
                        payload=command.serialized_payload(),
                    )

                    if request.output_schema is None:
                        raise AIConfigurationError(
                            "Los procesos académicos requieren "
                            "una salida estructurada."
                        )

            except (
                AIPolicyViolationError,
                AIConfigurationError,
            ) as error:
                routing.block(
                    step=step,
                    agent_profile_id=profile.id,
                    policy_id=policy.id,
                    destination=configuration.mode,
                    reason_code=error.code,
                )

                blocked_error = error

            else:
                decision = routing.allow(
                    step=step,
                    resolved=resolved,
                    anonymized=(
                        configuration.mode
                        == AIExecutionMode.CLOUD
                    ),
                )

                call = AIModelCallService.create(
                    db=db,
                    decision=decision,
                    resolved=resolved,
                    request=request,
                )

                prepared = AIPreparedGeneration(
                    step_id=step.id,
                    routing_decision_id=decision.id,
                    model_call_id=call.id,
                    resolved=resolved,
                    request=request,
                )

        if blocked_error is not None:
            raise blocked_error

        if prepared is None:
            raise AIConfigurationError(
                "No se pudo preparar la ejecución."
            )

        return prepared

    @staticmethod
    def _get_step(
        db: Session,
        command: AIGenerationCommand,
    ) -> ExecutionStep:
        statement = (
            select(ExecutionStep)
            .where(
                ExecutionStep.id == command.step_id
            )
            .with_for_update()
        )

        step = db.scalar(statement)

        if step is None:
            raise AIExecutionStepNotFoundError(
                "El paso de ejecución no existe."
            )

        if step.status != "running":
            raise AIExecutionStepStateError(
                "El paso debe encontrarse en ejecución."
            )

        return step
