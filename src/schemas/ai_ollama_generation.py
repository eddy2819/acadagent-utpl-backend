"""Native Ollama chat generation contracts."""

from typing import Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    NonNegativeInt,
    PositiveInt,
    StrictBool,
    model_validator,
)


class OllamaRequestContract(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
        allow_inf_nan=False,
    )


class OllamaResponseContract(BaseModel):
    model_config = ConfigDict(
        extra="ignore",
        frozen=True,
        hide_input_in_errors=True,
        allow_inf_nan=False,
    )


class OllamaChatMessage(OllamaRequestContract):
    role: Literal[
        "system",
        "user",
    ]

    content: str = Field(
        min_length=1,
        repr=False,
    )


class OllamaGenerationOptions(OllamaRequestContract):
    temperature: float = Field(
        default=0.1,
        ge=0,
        le=2,
    )

    num_ctx: PositiveInt

    num_predict: PositiveInt

    @model_validator(mode="after")
    def validate_token_limits(self) -> Self:
        if self.num_predict >= self.num_ctx:
            raise ValueError(
                "La salida debe ser menor "
                "que la ventana de contexto."
            )

        return self


class OllamaChatRequest(OllamaRequestContract):
    model: str = Field(
        min_length=1,
        max_length=150,
    )

    messages: tuple[
        OllamaChatMessage,
        OllamaChatMessage,
    ] = Field(
        repr=False
    )

    options: OllamaGenerationOptions

    format: dict[str, JsonValue] | None = Field(
        default=None,
        repr=False,
    )

    stream: Literal[False] = False

    think: bool = False

    truncate: Literal[False] = False

    shift: Literal[False] = False

    keep_alive: str = Field(
        default="5m",
        min_length=1,
        max_length=10,
    )

    @model_validator(mode="after")
    def validate_messages(self) -> Self:
        roles = tuple(
            message.role
            for message in self.messages
        )

        if roles != ("system", "user"):
            raise ValueError(
                "Se requieren mensajes system y user "
                "en ese orden."
            )

        return self


class OllamaAssistantMessage(OllamaResponseContract):
    role: Literal["assistant"]

    content: str = Field(
        repr=False,
    )

    tool_calls: list[dict[str, JsonValue]] | None = Field(
        default=None,
        repr=False,
    )


class OllamaChatResponse(OllamaResponseContract):
    model: str = Field(
        min_length=1
    )

    message: OllamaAssistantMessage = Field(
        repr=False
    )

    done: StrictBool

    done_reason: str | None = None

    total_duration: NonNegativeInt | None = None

    load_duration: NonNegativeInt | None = None

    prompt_eval_count: NonNegativeInt | None = None

    prompt_eval_duration: NonNegativeInt | None = None

    eval_count: NonNegativeInt | None = None

    eval_duration: NonNegativeInt | None = None
