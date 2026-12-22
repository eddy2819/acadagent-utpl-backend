"""Gemini operational validation and publication contracts."""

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

GeminiValidationScope = Literal["full", "model", "role", "case"]


class ValidationContract(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
        allow_inf_nan=False,
    )


class GeminiValidationAttempt(ValidationContract):
    """Individual provider invocation."""

    attempt: PositiveInt

    status: Literal["passed", "failed"]

    latency_ms: NonNegativeInt

    timeout_ms: PositiveInt

    error_code: str | None = None

    http_status: int | None = Field(
        default=None,
        ge=100,
        le=599,
    )

    recoverable: bool = False

    retry_after_seconds: float | None = Field(
        default=None,
        ge=0,
    )

    retry_wait_ms: NonNegativeInt = 0

    input_tokens: NonNegativeInt | None = None

    output_tokens: NonNegativeInt | None = None

    total_tokens: NonNegativeInt | None = None

    reasoning_tokens: NonNegativeInt | None = None


class GeminiCaseResult(ValidationContract):
    """Consolidated result of a synthetic validation case."""

    case_code: str

    role: AIConfigurationCode

    configuration_id: UUID

    configuration_version: PositiveInt

    configuration_fingerprint: str

    model: str

    status: Literal[
        "passed",
        "failed",
        "pending",
    ]

    latency_ms: NonNegativeInt = 0

    attempts: NonNegativeInt = 0

    input_tokens: NonNegativeInt | None = None

    output_tokens: NonNegativeInt | None = None

    total_tokens: NonNegativeInt | None = None

    reasoning_tokens: NonNegativeInt | None = None

    error_code: str | None = None

    http_status: int | None = Field(
        default=None,
        ge=100,
        le=599,
    )

    recoverable: bool = False

    retry_after_seconds: float | None = Field(
        default=None,
        ge=0,
    )

    retry_wait_ms: NonNegativeInt = 0

    pending_reason: str | None = None

    attempt_history: tuple[
        GeminiValidationAttempt,
        ...,
    ] = Field(default_factory=tuple)

    @computed_field
    @property
    def retries(self) -> int:
        return max(
            0,
            self.attempts - 1,
        )

    @computed_field
    @property
    def recovered(self) -> bool:
        return (
            self.status == "passed"
            and self.attempts > 1
        )


class GeminiValidationBudgetSummary(ValidationContract):
    """Budget consumed by the validation process."""

    max_calls: PositiveInt

    calls: NonNegativeInt

    max_output_tokens: PositiveInt

    reserved_output_tokens: NonNegativeInt

    max_model_time_ms: PositiveInt

    model_time_ms: NonNegativeInt

    max_duration_ms: PositiveInt

    elapsed_ms: NonNegativeInt

    retry_wait_ms: NonNegativeInt

    @computed_field
    @property
    def remaining_calls(self) -> int:
        return max(
            0,
            self.max_calls - self.calls,
        )

    @computed_field
    @property
    def remaining_output_tokens(self) -> int:
        return max(
            0,
            self.max_output_tokens
            - self.reserved_output_tokens,
        )


class GeminiValidationReport(ValidationContract):
    """Consolidated operational validation report."""

    validation_id: UUID

    version: str

    started_at: datetime

    finished_at: datetime

    scope: GeminiValidationScope = "full"

    selected_model: str | None = None

    selected_role: AIConfigurationCode | None = None

    selected_case: str | None = None

    stop_reason: str | None = None

    results: tuple[GeminiCaseResult, ...]

    budget: GeminiValidationBudgetSummary | None = None

    @computed_field
    @property
    def total_cases(self) -> int:
        return len(self.results)

    @computed_field
    @property
    def executed_cases(self) -> int:
        return sum(
            result.status != "pending"
            for result in self.results
        )

    @computed_field
    @property
    def passed(self) -> int:
        return sum(
            result.status == "passed"
            for result in self.results
        )

    @computed_field
    @property
    def failed(self) -> int:
        return sum(
            result.status == "failed"
            for result in self.results
        )

    @computed_field
    @property
    def pending(self) -> int:
        return sum(
            result.status == "pending"
            for result in self.results
        )

    @computed_field
    @property
    def recovered_cases(self) -> int:
        return sum(
            result.recovered
            for result in self.results
        )

    @computed_field
    @property
    def total_attempts(self) -> int:
        return sum(
            result.attempts
            for result in self.results
        )

    @computed_field
    @property
    def total_retries(self) -> int:
        return sum(
            result.retries
            for result in self.results
        )

    @computed_field
    @property
    def successful(self) -> bool:
        return (
            self.total_cases > 0
            and self.passed == self.total_cases
            and self.failed == 0
            and self.pending == 0
            and self.stop_reason is None
        )

    @computed_field
    @property
    def reported_tokens(self) -> int:
        total = 0

        for result in self.results:
            records = (
                result.attempt_history
                or (result,)
            )

            for record in records:
                if record.total_tokens is not None:
                    total += record.total_tokens

                else:
                    total += (
                        (record.input_tokens or 0)
                        + (record.output_tokens or 0)
                    )

        return total

    @computed_field
    @property
    def usage_complete(self) -> bool:
        if not self.results:
            return False

        return all(
            result.status != "pending"
            and result.input_tokens is not None
            and result.output_tokens is not None
            for result in self.results
        )

    @computed_field
    @property
    def unreported_attempts(self) -> int:
        return sum(
            attempt.input_tokens is None
            or attempt.output_tokens is None
            for result in self.results
            for attempt in result.attempt_history
        )

    @computed_field
    @property
    def total_latency_ms(self) -> int:
        return sum(
            result.latency_ms
            for result in self.results
        )

    @computed_field
    @property
    def total_retry_wait_ms(self) -> int:
        return sum(
            result.retry_wait_ms
            for result in self.results
        )

    @computed_field
    @property
    def average_latency_ms(self) -> float:
        if not self.executed_cases:
            return 0.0

        return round(
            self.total_latency_ms / self.executed_cases,
            2,
        )

    @computed_field
    @property
    def duration_ms(self) -> int:
        return int(
            (
                self.finished_at - self.started_at
            ).total_seconds()
            * 1000
        )

    @computed_field
    @property
    def failed_cases(self) -> tuple[str, ...]:
        return tuple(
            result.case_code
            for result in self.results
            if result.status == "failed"
        )

    @computed_field
    @property
    def pending_cases(self) -> tuple[str, ...]:
        return tuple(
            result.case_code
            for result in self.results
            if result.status == "pending"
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

    publications: tuple[
        GeminiPublicationResult,
        ...,
    ] = Field(default_factory=tuple)
