"""Ollama infrastructure and model discovery contracts."""

from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
)


class OllamaContract(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        hide_input_in_errors=True,
    )


class OllamaAPIContract(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="ignore",
        hide_input_in_errors=True,
        str_strip_whitespace=True,
    )


class OllamaVersionResponse(OllamaAPIContract):
    version: str = Field(
        min_length=1,
        max_length=100,
    )


class OllamaModelDetails(OllamaAPIContract):
    format: str | None = None

    family: str | None = None

    families: list[str] | None = None

    parameter_size: str | None = None

    quantization_level: str | None = None


class OllamaInstalledModel(OllamaAPIContract):
    name: str = Field(
        min_length=1,
        max_length=300,
    )

    model: str | None = None

    digest: str = Field(
        min_length=1,
        max_length=200,
    )

    size: int = Field(
        ge=0
    )

    modified_at: datetime | None = None

    details: OllamaModelDetails | None = None


class OllamaModelsResponse(OllamaAPIContract):
    models: list[OllamaInstalledModel]


class OllamaRunningModel(OllamaAPIContract):
    name: str = Field(
        min_length=1,
        max_length=300,
    )

    model: str | None = None

    digest: str | None = None

    size: int | None = Field(
        default=None,
        ge=0,
    )

    size_vram: int | None = Field(
        default=None,
        ge=0,
    )

    expires_at: datetime | None = None

    details: OllamaModelDetails | None = None


class OllamaRunningModelsResponse(OllamaAPIContract):
    models: list[OllamaRunningModel]


class OllamaModelInformation(OllamaAPIContract):
    capabilities: list[str] | None = None

    details: OllamaModelDetails | None = None


class OllamaHealthStatus(OllamaContract):
    provider: Literal["ollama"] = "ollama"

    enabled: bool

    configured: bool

    available: bool

    status: Literal[
        "available",
        "disabled",
        "unavailable",
        "timeout",
        "invalid_response",
    ]

    version: str | None = None

    latency_ms: int | None = Field(
        default=None,
        ge=0,
    )

    error_code: str | None = None

    checked_at: datetime


class OllamaModelVerification(OllamaContract):
    role: Literal[
        "document_extraction",
        "embeddings",
    ]

    expected_model: str

    required: bool

    installed: bool | None

    compatible: bool | None = None

    digest: str | None = None

    size_bytes: int | None = Field(
        default=None,
        ge=0,
    )

    parameter_size: str | None = None

    quantization_level: str | None = None

    capabilities: list[str] = Field(
        default_factory=list,
    )

    error_code: str | None = None


class OllamaVerificationReport(OllamaContract):
    provider: Literal["ollama"] = "ollama"

    status: Literal[
        "ready",
        "disabled",
        "unavailable",
        "verification_disabled",
        "missing_models",
        "incompatible_models",
        "verification_failed",
    ]

    ready: bool

    health: OllamaHealthStatus

    installed_models: list[str] = Field(
        default_factory=list,
    )

    missing_models: list[str] = Field(
        default_factory=list,
    )

    models: list[OllamaModelVerification] = Field(
        default_factory=list,
    )

    error_code: str | None = None

    checked_at: datetime
