"""Validated runtime configuration for AI operations."""

from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from src.enums import (
    AICapability,
    AIConfigurationCode,
    AIExecutionMode,
    AIModelType,
    AIProvider,
)
from src.schemas.ai_supervision import AISupervisionConfiguration, ExecutionLimits


class GenerationParameters(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    max_output_tokens: int = Field(
        ge=1,
        le=131072,
    )

    temperature: float | None = Field(
        default=None,
        ge=0,
        le=2,
        allow_inf_nan=False,
    )

    structured_output: bool = True


class EmbeddingParameters(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    batch_size: int = Field(
        ge=1,
        le=256,
    )


class AIRuntimeConfiguration(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    code: AIConfigurationCode

    version: int = Field(
        default=1,
        ge=1,
    )

    provider: AIProvider

    mode: AIExecutionMode

    model: str = Field(
        min_length=1,
        max_length=150,
    )

    model_version: str = Field(
        min_length=1,
        max_length=150,
    )

    model_type: AIModelType

    required_capabilities: frozenset[AICapability]

    timeout_ms: int = Field(
        ge=1000,
        le=600000,
    )

    max_retries: int = Field(
        ge=0,
        le=10,
    )

    generation: GenerationParameters | None = None

    embedding: EmbeddingParameters | None = None

    @model_validator(mode="after")
    def validate_parameters(self):
        if self.model_type == AIModelType.GENERATIVE:
            if self.generation is None:
                raise ValueError(
                    "El modelo generativo requiere "
                    "parámetros de generación."
                )

            if self.embedding is not None:
                raise ValueError(
                    "Un modelo generativo no admite "
                    "parámetros de embeddings."
                )

        if self.model_type == AIModelType.EMBEDDING:
            if self.embedding is None:
                raise ValueError(
                    "El modelo de embeddings requiere "
                    "parámetros de vectorización."
                )

            if self.generation is not None:
                raise ValueError(
                    "Un modelo de embeddings no admite "
                    "parámetros de generación."
                )

        if not self.required_capabilities:
            raise ValueError(
                "Se requiere al menos una capacidad."
            )

        return self

    def database_parameters(self) -> dict:
        if self.generation is not None:
            return self.generation.model_dump(
                mode="json",
                exclude_none=True,
            )

        if self.embedding is not None:
            return self.embedding.model_dump(
                mode="json",
                exclude_none=True,
            )

        return {}


class RAGRuntimeConfiguration(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    enabled: bool

    top_k: int = Field(
        ge=1,
        le=100,
    )

    chunk_size: int = Field(
        ge=50,
        le=8192,
    )

    chunk_overlap: int = Field(
        ge=0,
        le=4096,
    )

    chunk_unit: Literal["tokens"] = "tokens"

    preprocessing_version: str = Field(
        min_length=1,
        max_length=50,
    )

    @model_validator(mode="after")
    def validate_chunks(self):
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError(
                "El solapamiento debe ser inferior "
                "al tamaño del fragmento."
            )

        return self


class AIGovernanceConfiguration(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    anonymize_inputs: bool

    require_evidence: bool

    require_human_review: Literal[True]

    supervision: AISupervisionConfiguration
    execution_limits: ExecutionLimits

    track_usage: bool

    track_costs: bool
