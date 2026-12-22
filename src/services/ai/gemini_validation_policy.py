"""Operational resilience policies for Gemini validation."""

from dataclasses import dataclass

from src.ai.configuration.settings import AISettings
from src.ai.exceptions import (
    AIConfigurationError,
    AIError,
    AIExecutionDeadlineError,
    AIProviderConnectionError,
    AIProviderError,
    AIProviderRateLimitError,
    AIProviderTimeoutError,
    AIProviderUnavailableError,
)
from src.ai.execution.retry import RetryPolicy
from src.enums import AIConfigurationCode
from src.schemas.ai_runtime import AIRuntimeConfiguration


@dataclass(frozen=True, slots=True)
class ValidationErrorDecision:
    """Safe classification of a validation failure."""

    code: str

    recoverable: bool

    retry_allowed: bool

    status_code: int | None = None

    retry_after_seconds: float | None = None


class GeminiValidationPolicy:
    """Resolve institutional validation policies."""

    def __init__(
        self,
        settings: AISettings,
    ):
        self._settings = settings

        self._retry_policy = RetryPolicy(
            max_retries=settings.ai_validation_max_retries,
            initial_delay_seconds=(
                settings.ai_retry_initial_delay_ms / 1000
            ),
            max_delay_seconds=(
                settings.ai_retry_max_delay_ms / 1000
            ),
            multiplier=settings.ai_retry_multiplier,
        )

    def resolve_timeout_ms(
        self,
        runtime: AIRuntimeConfiguration,
    ) -> int:
        settings = self._settings

        timeouts = {
            AIConfigurationCode.ORCHESTRATOR: (
                settings.ai_validation_orchestrator_timeout_ms
            ),
            AIConfigurationCode.ORCHESTRATOR_REVIEW: (
                settings.ai_validation_reviewer_timeout_ms
            ),
            AIConfigurationCode.ORCHESTRATOR_FINAL_REVIEW: (
                settings.ai_validation_final_reviewer_timeout_ms
            ),
            AIConfigurationCode.HOMOLOGATION: (
                settings.ai_validation_homologation_timeout_ms
            ),
            AIConfigurationCode.TIC_VALIDATION: (
                settings.ai_validation_tic_timeout_ms
            ),
        }

        timeout = timeouts.get(runtime.code)

        if timeout is None:
            raise AIConfigurationError(
                f"Rol Gemini no autorizado: {runtime.code.value}."
            )

        return min(
            timeout,
            runtime.timeout_ms,
            settings.ai_execution_timeout_ms,
        )

    def resolve_max_retries(
        self,
        runtime: AIRuntimeConfiguration,
    ) -> int:
        return min(
            runtime.max_retries,
            self._settings.ai_max_retries,
            self._settings.ai_validation_max_retries,
        )

    def classify(
        self,
        error: AIError,
    ) -> ValidationErrorDecision:
        status_code = getattr(
            error,
            "status_code",
            None,
        )

        retry_after = getattr(
            error,
            "retry_after_seconds",
            None,
        )

        recoverable = False
        retry_allowed = False

        if isinstance(
            error,
            (
                AIProviderUnavailableError,
                AIProviderRateLimitError,
            ),
        ):
            recoverable = True
            retry_allowed = True

        elif isinstance(
            error,
            AIExecutionDeadlineError,
        ):
            recoverable = True
            retry_allowed = False

        elif isinstance(
            error,
            AIProviderTimeoutError,
        ):
            recoverable = True
            retry_allowed = (
                self._settings.ai_validation_retry_timeouts
            )

        elif isinstance(
            error,
            AIProviderConnectionError,
        ):
            recoverable = True
            retry_allowed = (
                self._settings.ai_validation_retry_connections
            )

        if (
            retry_after is not None
            and retry_after
            > self._settings.ai_validation_max_retry_after_seconds
        ):
            retry_allowed = False

        return ValidationErrorDecision(
            code=error.code,
            recoverable=recoverable,
            retry_allowed=retry_allowed,
            status_code=status_code,
            retry_after_seconds=retry_after,
        )

    def retry_delay_seconds(
        self,
        *,
        attempt: int,
        error: AIProviderError,
    ) -> float:
        return self._retry_policy.calculate_delay(
            attempt=attempt,
            error=error,
        )
