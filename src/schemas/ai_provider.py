"""Public schemas for AI provider metadata."""

from pydantic import BaseModel, ConfigDict, Field

from src.enums import (
    AICapability,
    AIExecutionMode,
    AIModelType,
    AIProvider,
    AIProviderStatus,
)


class AIModelRead(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    name: str

    model_type: AIModelType

    capabilities: tuple[AICapability, ...]


class AIProviderRead(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    provider: AIProvider

    mode: AIExecutionMode

    status: AIProviderStatus

    requires_credentials: bool

    models: tuple[AIModelRead, ...] = Field(
        default_factory=tuple
    )


class AIProviderListRead(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    total: int

    items: tuple[AIProviderRead, ...] = Field(
        default_factory=tuple
    )
