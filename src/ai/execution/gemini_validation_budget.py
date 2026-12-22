"""Execution budget for Gemini operational validation."""

from dataclasses import dataclass
from time import monotonic

from src.ai.configuration.settings import AISettings


@dataclass(slots=True)
class GeminiValidationBudget:
    """Track validation calls, token reservations and time."""

    max_calls: int

    max_output_tokens: int

    max_model_time_ms: int

    max_duration_ms: int

    started_at: float

    calls: int = 0

    reserved_output_tokens: int = 0

    model_time_ms: int = 0

    retry_wait_ms: int = 0

    @classmethod
    def from_settings(
        cls,
        settings: AISettings,
    ) -> "GeminiValidationBudget":
        limits = settings.execution_limits()

        return cls(
            max_calls=limits.max_calls,
            max_output_tokens=limits.max_output_tokens,
            max_model_time_ms=limits.max_model_time_ms,
            max_duration_ms=settings.ai_validation_max_duration_ms,
            started_at=monotonic(),
        )

    @property
    def elapsed_ms(self) -> int:
        return int(
            (monotonic() - self.started_at) * 1000
        )

    @property
    def remaining_duration_ms(self) -> int:
        return max(
            0,
            self.max_duration_ms - self.elapsed_ms,
        )

    @property
    def remaining_model_time_ms(self) -> int:
        return max(
            0,
            self.max_model_time_ms - self.model_time_ms,
        )

    def available_timeout_ms(
        self,
        requested_timeout_ms: int,
    ) -> int:
        return min(
            requested_timeout_ms,
            self.remaining_duration_ms,
            self.remaining_model_time_ms,
        )

    def check(
        self,
        *,
        output_tokens: int,
    ) -> str | None:
        if self.calls >= self.max_calls:
            return "validation_call_budget_exhausted"

        if (
            self.reserved_output_tokens + output_tokens
            > self.max_output_tokens
        ):
            return "validation_token_budget_exhausted"

        if self.remaining_model_time_ms < 1000:
            return "validation_model_time_exhausted"

        if self.remaining_duration_ms < 1000:
            return "validation_duration_exhausted"

        return None

    def reserve(
        self,
        *,
        output_tokens: int,
    ) -> None:
        reason = self.check(
            output_tokens=output_tokens,
        )

        if reason is not None:
            raise ValueError(reason)

        self.calls += 1

        self.reserved_output_tokens += output_tokens

    def register_latency(
        self,
        latency_ms: int,
    ) -> None:
        self.model_time_ms += max(
            0,
            latency_ms,
        )

    def register_retry_wait(
        self,
        wait_ms: int,
    ) -> None:
        self.retry_wait_ms += max(
            0,
            wait_ms,
        )

    def can_wait(
        self,
        seconds: float,
    ) -> bool:
        return (
            seconds >= 0
            and seconds * 1000 + 1000
            <= self.remaining_duration_ms
        )
