"""Persistence and lifecycle of academic model calls."""

from datetime import UTC
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import (
    Session,
    sessionmaker,
)

from src.ai.exceptions import AITraceabilityError
from src.ai.observability.usage import AIUsageTracker
from src.config import get_settings
from src.models.model_call import ModelCall
from src.models.routing_decision import RoutingDecision
from src.schemas.ai_academic_review import ReviewOutcome
from src.schemas.ai_execution import AIPreparedGeneration
from src.schemas.ai_generation import (
    GenerationRequest,
    GenerationResponse,
)
from src.schemas.ai_resolution import AIResolvedExecution
from src.schemas.ai_supervision import AIReviewResult
from src.services.ai.academic_review import record_review
from src.services.ai.output_validation_service import (
    AIOutputValidationService,
)
from src.services.ai.review_rules import fingerprint


class AIModelCallService:
    def __init__(
        self,
        sessions: sessionmaker[Session],
        *,
        usage_tracker: AIUsageTracker | None = None,
    ):
        self._sessions = sessions

        self._usage_tracker = (
            usage_tracker
            if usage_tracker is not None
            else AIUsageTracker(
                settings=get_settings()
            )
        )
    @staticmethod
    def create(
        *,
        db: Session,
        decision: RoutingDecision,
        resolved: AIResolvedExecution,
        request: GenerationRequest,
    ) -> ModelCall:
        if decision.decision != "allow":
            raise AITraceabilityError(
                "Una decisión bloqueada no admite llamadas."
            )

        parameters = {
            "provider": request.provider.value,
            "configuration_code": resolved.configuration.code.value,
            "configuration_version": resolved.configuration.version,
            "destination": resolved.authorization.destination.value,
            "agent": resolved.agent.value,
            "node": resolved.node.value,
            "model": request.model,
            "configuration_id": str(
                request.configuration_id
            ),
            "agent_profile_id": str(
                request.agent_profile_id
            ),
            "agent_profile_version": (
                resolved.agent_profile_version
            ),
            "template_id": str(
                request.template_id
            ),
            "template_version": (
                resolved.template.version
            ),
            "template_sha256": (
                resolved.template.sha256
            ),
            "policy_id": str(
                request.policy_id
            ),
            "policy_version": (
                resolved.authorization.policy_version
            ),
            "filter_version": (
                resolved.authorization.filter_version
            ),
            "workflow_version": (
                resolved.workflow_version
            ),
            "max_output_tokens": (
                request.max_output_tokens
            ),
            "timeout_ms": request.timeout_ms,
            "max_retries": request.max_retries,
            "structured_output": (
                request.output_schema is not None
            ),
        }

        call = ModelCall(
            routing_decision_id=decision.id,
            decision="allow",
            status="running",
            parameters=parameters,
            temperature=(
                Decimal(str(request.temperature))
                if request.temperature is not None
                else None
            ),
        )

        db.add(call)

        db.flush()

        return call

    @staticmethod
    def _get_locked(
        db: Session,
        call_id: UUID,
    ) -> ModelCall:
        statement = (
            select(ModelCall)
            .where(
                ModelCall.id == call_id
            )
            .with_for_update()
        )

        call = db.scalar(statement)

        if call is None:
            raise AITraceabilityError(
                "La llamada al modelo no existe."
            )

        if call.status != "running":
            raise AITraceabilityError(
                "La llamada ya fue finalizada."
            )

        return call

    @staticmethod
    def _apply_response(
        self,
        call: ModelCall,
        response: GenerationResponse,
    ) -> None:
        call.latency_ms = response.latency_ms

        call.input_tokens = response.usage.input_tokens

        call.output_tokens = response.usage.output_tokens

        call.parameters = {
            **(call.parameters or {}),
            "provider_request_id": (
                response.provider_request_id
            ),
            "model_version": response.model_version,
            "provider_status": response.status,
            "attempts": response.attempts,
            "queue_wait_ms": response.queue_wait_ms,
            "retry_wait_ms": response.retry_wait_ms,
            "total_tokens": response.usage.total_tokens,
            "cached_tokens": response.usage.cached_tokens,
            "reasoning_tokens": (
                response.usage.reasoning_tokens
            ),
        }

    def _apply_response(
        self,
        call: ModelCall,
        response: GenerationResponse,
    ) -> None:
        reference_date = (
            call.created_at.astimezone(UTC).date()
        )

        self._usage_tracker.apply(
            call=call,
            response=response,
            reference_date=reference_date,
        )

    def complete(
        self,
        *,
        prepared: AIPreparedGeneration,
        response: GenerationResponse,
    ) -> ReviewOutcome | None:
        with self._sessions.begin() as db:
            call = self._get_locked(
                db,
                prepared.model_call_id,
            )

            self._apply_response(
                call,
                response,
            )

            if response.content is not None:
                call.parameters = {
                    **(call.parameters or {}),
                    "output_sha256": fingerprint(response.content),
                }
            call.status = "succeeded"

            call.output_valid = True

            call.error_code = None

            AIOutputValidationService.record(
                db=db,
                model_call_id=call.id,
                template_version=(
                    prepared.resolved.template.version
                ),
                valid=True,
            )
            if "review_scope" in (call.parameters or {}):
                return record_review(db, call, prepared.request.execution_id,
                                     AIReviewResult.model_validate(response.content))
            return None

    def fail(
        self,
        *,
        prepared: AIPreparedGeneration,
        error_code: str,
        latency_ms: int,
        response: GenerationResponse | None = None,
        attempts: int | None = None,
        invalid_output: bool = False,
        cancelled: bool = False,
    ) -> None:
        with self._sessions.begin() as db:
            call = self._get_locked(
                db,
                prepared.model_call_id,
            )

            call.status = (
                "cancelled"
                if cancelled
                else "failed"
            )

            call.error_code = error_code

            call.latency_ms = latency_ms

            if response is not None:
                self._apply_response(
                    call,
                    response,
                )

                if response.status in {
                    "blocked",
                    "incomplete",
                }:
                    call.status = response.status

            elif attempts is not None:
                call.parameters = {
                    **(call.parameters or {}),
                    "attempts": attempts,
                }

            record_review(db, call, prepared.request.execution_id, None)

            if invalid_output:
                call.output_valid = False

                AIOutputValidationService.record(
                    db=db,
                    model_call_id=call.id,
                    template_version=(
                        prepared.resolved.template.version
                    ),
                    valid=False,
                    error_code=error_code,
                )
