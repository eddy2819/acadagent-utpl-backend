"""Internal generation contracts. Never accept these directly from an HTTP body."""

from typing import Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    NonNegativeInt,
    PositiveInt,
    model_validator,
    NonNegativeInt
)
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    NonNegativeInt,
    PositiveInt,
    model_validator,
)

from src.enums import AIProvider, AIRoutingDecision
from src.schemas.ai_resolution import AIResolvedExecution


class GenerationContract(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, hide_input_in_errors=True, allow_inf_nan=False
    )


class GenerationRequest(GenerationContract):
    execution_id: UUID
    configuration_id: UUID
    agent_profile_id: UUID
    template_id: UUID
    policy_id: UUID
    provider: AIProvider
    model: str = Field(min_length=1)
    system_instruction: str = Field(min_length=1, repr=False)
    input_text: str = Field(min_length=1, repr=False)
    output_schema: dict[str, JsonValue] | None = Field(default=None, repr=False)
    max_output_tokens: PositiveInt
    temperature: float | None = Field(default=None, ge=0, le=2)
    timeout_ms: int = Field(ge=1000, le=600000)
    max_retries: int = Field(
        default=0,
        ge=0,
        le=10,
    )

    @classmethod
    def from_prepared(
        cls, resolved: AIResolvedExecution, messages: list[dict[str, str]]
    ) -> Self:
        """Only use the output of AIConfigurationResolver.prepare_messages."""
        config = resolved.configuration
        authorization = resolved.authorization
        params = config.generation
        if (
            params is None
            or authorization.decision != AIRoutingDecision.ALLOW
            or authorization.process_type != resolved.process_type
            or authorization.destination != config.mode
        ):
            raise ValueError("Configuración generativa o autorización incompatible.")
        if [msg.get("role") for msg in messages] != ["system", "user"]:
            raise ValueError("Se requieren instrucciones y una entrada autorizada.")
        if messages[0].get("content") != resolved.template.content:
            raise ValueError("La instrucción no corresponde a la plantilla resuelta.")
        return cls(
            execution_id=resolved.execution_id,
            configuration_id=resolved.configuration_id,
            agent_profile_id=resolved.agent_profile_id,
            template_id=resolved.template.id,
            policy_id=authorization.policy_id,
            provider=config.provider,
            model=config.model,
            system_instruction=messages[0]["content"],
            input_text=messages[1]["content"],
            output_schema=resolved.template.output_schema
            if params.structured_output
            else None,
            max_output_tokens=min(
                resolved.output_token_limit, params.max_output_tokens
            ),
            temperature=params.temperature,
            timeout_ms=config.timeout_ms,
            max_retries=config.max_retries,

        )


class GenerationUsage(GenerationContract):
    input_tokens: NonNegativeInt | None = None
    output_tokens: NonNegativeInt | None = None
    total_tokens: NonNegativeInt | None = None
    reasoning_tokens: NonNegativeInt | None = None
    cached_tokens: NonNegativeInt | None = None

class GenerationPerformance(GenerationContract):
    total_duration_ms: NonNegativeInt | None = None

    load_duration_ms: NonNegativeInt | None = None

    prompt_eval_duration_ms: NonNegativeInt | None = None

    generation_duration_ms: NonNegativeInt | None = None

    tokens_per_second: float | None = Field(
        default=None,
        ge=0,
    )

class GenerationResponse(GenerationContract):
    provider: AIProvider
    model: str = Field(min_length=1)
    model_version: str | None = None
    provider_request_id: str | None = None
    status: Literal["succeeded", "incomplete", "blocked", "failed"]
    finish_reason: str | None = None
    text: str | None = Field(default=None, repr=False)
    content: dict[str, JsonValue] | None = Field(default=None, repr=False)
    usage: GenerationUsage = Field(default_factory=GenerationUsage)
    performance: GenerationPerformance | None = None
    latency_ms: NonNegativeInt
    attempts: PositiveInt = 1

    queue_wait_ms: NonNegativeInt = 0

    retry_wait_ms: NonNegativeInt = 0

    @model_validator(mode="after")
    def require_result(self) -> Self:
        if (
            self.status == "succeeded"
            and not (self.text or "").strip()
            and self.content is None
        ):
            raise ValueError("Una respuesta completa requiere texto o contenido JSON.")
        return self
