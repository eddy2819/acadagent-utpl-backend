"""Internal contracts for ordered embeddings of authorized local text."""

from math import hypot, isclose
from typing import Annotated, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    NonNegativeInt,
    PositiveInt,
    field_validator,
    model_validator,
)

from src.enums import AIProvider


class EmbeddingContract(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, hide_input_in_errors=True, allow_inf_nan=False
    )


class EmbeddingRequest(EmbeddingContract):
    texts: tuple[Annotated[str, Field(strict=True)], ...] = Field(
        min_length=1, repr=False
    )

    @field_validator("texts")
    @classmethod
    def check_texts(cls, texts: tuple[str, ...]) -> tuple[str, ...]:
        if any(not text.strip() for text in texts):
            raise ValueError("Cada fragmento debe contener texto.")
        return texts


Component = Annotated[float, Field(strict=True, allow_inf_nan=False)]
Vector = tuple[Component, ...]


class EmbeddingBatch(EmbeddingContract):
    vectors: tuple[Vector, ...] = Field(min_length=1, repr=False)
    dimension: PositiveInt
    input_tokens: Annotated[int, Field(strict=True, ge=0)] | None = None
    attempts: PositiveInt = 1
    queue_wait_ms: NonNegativeInt = 0
    retry_wait_ms: NonNegativeInt = 0

    @model_validator(mode="after")
    def validate_vectors(self) -> Self:
        for vector in self.vectors:
            if len(vector) != self.dimension:
                raise ValueError("Dimensión de embedding incompatible.")
            if not isclose(hypot(*vector), 1.0, abs_tol=1e-3):
                raise ValueError("El vector no tiene norma unitaria.")
        return self


class EmbeddingResult(EmbeddingBatch):
    provider: AIProvider
    model: str
    model_version: str
    configuration_version: PositiveInt
    batches: PositiveInt
    latency_ms: NonNegativeInt
