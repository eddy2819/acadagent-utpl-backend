"""Persistence of academic AI routing decisions."""

from uuid import UUID

from sqlalchemy import (
    func,
    select,
)
from sqlalchemy.orm import Session

from src.ai.exceptions import (
    AIExecutionStepStateError,
    AIPolicyViolationError,
)
from src.enums import (
    AIExecutionMode,
    AIRoutingDecision,
)
from src.models.execution_step import ExecutionStep
from src.models.model_call import ModelCall
from src.models.routing_decision import RoutingDecision
from src.schemas.ai_resolution import AIResolvedExecution


class AIRoutingService:
    def __init__(
        self,
        db: Session,
    ):
        self.db = db

    def _next_attempt(
        self,
        step_id: UUID,
    ) -> int:
        statement = (
            select(
                func.max(
                    RoutingDecision.attempt
                )
            )
            .where(
                RoutingDecision.step_id == step_id
            )
        )

        current = self.db.scalar(statement)

        return (current or 0) + 1

    def _ensure_available(
        self,
        step_id: UUID,
    ) -> None:
        statement = (
            select(ModelCall.id)
            .join(
                RoutingDecision,
                RoutingDecision.id
                == ModelCall.routing_decision_id,
            )
            .where(
                RoutingDecision.step_id == step_id,
                ModelCall.status.in_(
                    ("running", "succeeded")
                ),
            )
            .limit(1)
        )

        if self.db.scalar(statement) is not None:
            raise AIExecutionStepStateError(
                "El paso ya tiene una llamada activa "
                "o completada."
            )

    def allow(
        self,
        *,
        step: ExecutionStep,
        resolved: AIResolvedExecution,
        anonymized: bool,
    ) -> RoutingDecision:
        self._ensure_available(step.id)

        authorization = resolved.authorization

        if authorization.decision != AIRoutingDecision.ALLOW:
            raise AIPolicyViolationError(
                "La política no autorizó la llamada."
            )

        if (
            authorization.destination == AIExecutionMode.CLOUD
            and not anonymized
        ):
            raise AIPolicyViolationError(
                "La ejecución cloud requiere anonimización."
            )

        return self._create(
            step=step,
            agent_profile_id=resolved.agent_profile_id,
            policy_id=authorization.policy_id,
            destination=authorization.destination,
            decision=AIRoutingDecision.ALLOW,
            reason_code=authorization.reason.value,
            anonymized=anonymized,
        )

    def block(
        self,
        *,
        step: ExecutionStep,
        agent_profile_id: UUID,
        policy_id: UUID,
        destination: AIExecutionMode,
        reason_code: str,
    ) -> RoutingDecision:
        return self._create(
            step=step,
            agent_profile_id=agent_profile_id,
            policy_id=policy_id,
            destination=destination,
            decision=AIRoutingDecision.BLOCK,
            reason_code=reason_code,
            anonymized=False,
        )

    def _create(
        self,
        *,
        step: ExecutionStep,
        agent_profile_id: UUID,
        policy_id: UUID,
        destination: AIExecutionMode,
        decision: AIRoutingDecision,
        reason_code: str,
        anonymized: bool,
    ) -> RoutingDecision:
        record = RoutingDecision(
            step_id=step.id,
            execution_id=step.execution_id,
            agent_profile_id=agent_profile_id,
            policy_id=policy_id,
            node=step.node,
            attempt=self._next_attempt(step.id),
            destination=destination.value,
            decision=decision.value,
            reason_code=reason_code,
            anonymized=anonymized,
        )

        self.db.add(record)

        self.db.flush()

        return record
