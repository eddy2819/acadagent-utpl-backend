"""Operational Gemini validation contracts."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    NonNegativeInt,
    PositiveInt,
    computed_field,
)

from src.enums import AIConfigurationCode


class ValidationContract(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
    )


class GeminiCaseResult(ValidationContract):
    case_code: str

    role: AIConfigurationCode

    configuration_id: UUID

    configuration_version: PositiveInt

    configuration_fingerprint: str

    model: str

    status: Literal["passed", "failed"]

    latency_ms: NonNegativeInt = 0

    attempts: NonNegativeInt = 0

    input_tokens: NonNegativeInt | None = None

    output_tokens: NonNegativeInt | None = None

    total_tokens: NonNegativeInt | None = None

    reasoning_tokens: NonNegativeInt | None = None

    error_code: str | None = None


class GeminiValidationReport(ValidationContract):
    validation_id: UUID

    version: str

    started_at: datetime

    finished_at: datetime

    results: tuple[GeminiCaseResult, ...]

    @computed_field
    @property
    def total_cases(self) -> int:
        return len(self.results)

    @computed_field
    @property
    def passed(self) -> int:
        return sum(result.status == "passed" for result in self.results)

    @computed_field
    @property
    def failed(self) -> int:
        return self.total_cases - self.passed

    @computed_field
    @property
    def successful(self) -> bool:
        return self.total_cases > 0 and self.failed == 0

    @computed_field
    @property
    def reported_tokens(self) -> int:
        return sum(
            result.total_tokens
            or ((result.input_tokens or 0) + (result.output_tokens or 0))
            for result in self.results
        )

    @computed_field
    @property
    def usage_complete(self) -> bool:
        return bool(self.results) and all(
            result.input_tokens is not None and result.output_tokens is not None
            for result in self.results
        )

    @computed_field
    @property
    def total_latency_ms(self) -> int:
        return sum(result.latency_ms for result in self.results)

    @computed_field
    @property
    def average_latency_ms(self) -> float:
        if not self.results:
            return 0.0

        return round(
            self.total_latency_ms / self.total_cases,
            2,
        )


class GeminiPublicationResult(ValidationContract):
    role: AIConfigurationCode

    configuration_id: UUID

    version: PositiveInt

    model: str

    status: Literal[
        "published",
        "already_published",
    ]

    published_at: datetime


class GeminiOperationalResult(ValidationContract):
    validation: GeminiValidationReport

    publications: tuple[GeminiPublicationResult, ...] = Field(default_factory=tuple)
