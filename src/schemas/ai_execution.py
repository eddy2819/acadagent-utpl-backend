"""Internal contracts for academic AI generation."""

from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    PositiveInt,
)

from src.enums import AIAllowedField
from src.schemas.ai_academic_review import ReviewOutcome
from src.schemas.ai_generation import (
    GenerationRequest,
    GenerationResponse,
)
from src.schemas.ai_resolution import AIResolvedExecution


class AIExecutionContract(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
        allow_inf_nan=False,
    )


class AIGenerationCommand(AIExecutionContract):
    step_id: UUID

    payload: dict[AIAllowedField, JsonValue] = Field(
        min_length=1,
        repr=False,
    )

    priority: PositiveInt = 1
    review_target_call_id: UUID | None = None

    @property
    def requested_fields(
        self,
    ) -> frozenset[AIAllowedField]:
        return frozenset(self.payload)

    def serialized_payload(self) -> dict:
        return self.model_dump(
            mode="json"
        )["payload"]


class AIPreparedGeneration(AIExecutionContract):
    step_id: UUID

    routing_decision_id: UUID

    model_call_id: UUID

    resolved: AIResolvedExecution = Field(
        repr=False
    )

    request: GenerationRequest = Field(
        repr=False
    )


class AIGenerationResult(AIExecutionContract):
    execution_id: UUID

    step_id: UUID

    routing_decision_id: UUID

    model_call_id: UUID

    response: GenerationResponse = Field(
        repr=False
    )

    output_valid: bool
    review: ReviewOutcome | None = None
