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
