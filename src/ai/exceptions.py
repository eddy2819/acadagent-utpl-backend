"""Domain exceptions for artificial intelligence services."""


class AIError(Exception):
    """Base exception for artificial intelligence services."""

    code = "ai_error"


class AIConfigurationError(AIError):
    """Invalid or inconsistent AI configuration."""

    code = "ai_configuration_error"


class AIProviderNotFoundError(AIConfigurationError):
    """The requested provider is not registered."""

    code = "ai_provider_not_found"


class AIProviderDisabledError(AIConfigurationError):
    """The requested provider is disabled."""

    code = "ai_provider_disabled"


class AIMissingCredentialsError(AIConfigurationError):
    """The provider requires credentials."""

    code = "ai_missing_credentials"


class AIUnsupportedCapabilityError(AIConfigurationError):
    """The model does not support the requested capability."""

    code = "ai_unsupported_capability"


class AIModelNotFoundError(AIConfigurationError):
    """The requested model is not registered."""

    code = "ai_model_not_found"


class AIConfigurationNotFoundError(AIConfigurationError):
    """The requested configuration does not exist."""

    code = "ai_configuration_not_found"


class AIPolicyViolationError(AIError):
    """An operation violates an AI usage policy."""

    code = "ai_policy_violation"


class AIProviderError(AIError):
    """Normalized provider error without sensitive payloads."""

    code = "ai_provider_error"

    retryable = False

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retry_after_seconds: float | None = None,
    ):
        super().__init__(message)

        self.status_code = status_code

        self.retry_after_seconds = retry_after_seconds

        self.attempts = 1

class AIClientInitializationError(AIProviderError):
    code = "ai_client_initialization_error"


class AIClientClosedError(AIProviderError):
    code = "ai_client_closed"


class AIProviderTimeoutError(AIProviderError):
    code = "ai_provider_timeout"


class AIProviderAuthenticationError(AIProviderError):
    code = "ai_provider_authentication_error"


class AIProviderRateLimitError(AIProviderError):
    code = "ai_provider_rate_limit"

    retryable = True

class AIProviderResponseError(AIProviderError):
    code = "ai_provider_response_error"

class AIProviderUnavailableError(AIProviderError):
    code = "ai_provider_unavailable"

    retryable = True


class AIProviderConnectionError(AIProviderError):
    code = "ai_provider_connection"

    retryable = False


class AIProviderInvalidRequestError(AIProviderError):
    code = "ai_provider_invalid_request"


class AIProviderModelError(AIProviderError):
    code = "ai_provider_model_not_found"


class AIProviderQuotaError(AIProviderError):
    code = "ai_provider_quota_exceeded"


class AIProviderSafetyError(AIProviderError):
    code = "ai_provider_safety_block"


class AIConcurrencyTimeoutError(AIProviderError):
    code = "ai_concurrency_timeout"


class AIExecutionDeadlineError(AIProviderTimeoutError):
    code = "ai_execution_deadline"
