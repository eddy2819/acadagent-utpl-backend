"""Per-execution reservations for model calls, held until the routing transaction commits."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.ai.exceptions import AIExecutionBudgetError
from src.config import get_settings
from src.models.model_call import ModelCall
from src.models.routing_decision import RoutingDecision
from src.schemas.ai_generation import GenerationRequest
from src.schemas.ai_supervision import ExecutionLimits


def check_reservation(
    rows, request: GenerationRequest, limits: ExecutionLimits
) -> None:
    calls = 1
    tokens = request.max_output_tokens
    latency = request.timeout_ms
    for parameters, output_tokens, latency_ms in rows:
        calls += 1
        data = parameters or {}
        # Pending calls and missing usage keep their original reservations.
        tokens += (
            output_tokens
            if output_tokens is not None
            else data.get("max_output_tokens", limits.max_output_tokens)
        )
        latency += (
            latency_ms
            if latency_ms is not None
            else data.get("timeout_ms", limits.max_model_time_ms)
        )
    if (
        calls > limits.max_calls
        or tokens > limits.max_output_tokens
        or latency > limits.max_model_time_ms
    ):
        raise AIExecutionBudgetError(
            "Se agotó el presupuesto de generación de la ejecución."
        )


def reserve_generation(
    db: Session, execution_id: UUID, request: GenerationRequest
) -> None:
    # AIExecutionService locks the execution row through reservation and insert.
    rows = db.execute(
        select(ModelCall.parameters, ModelCall.output_tokens, ModelCall.latency_ms)
        .join(RoutingDecision, RoutingDecision.id == ModelCall.routing_decision_id)
        .where(RoutingDecision.execution_id == execution_id)
    )
    check_reservation(rows, request, get_settings().execution_limits())
