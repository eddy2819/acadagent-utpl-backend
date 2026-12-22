"""Check live provider metadata without sending academic content."""

from src.ai.configuration.registry import get_ai_provider_registry
from src.ai.exceptions import AIConfigurationError
from src.enums import AIConfigurationCode, AIProvider
from src.integrations.gemini_client import GeminiClient
from src.schemas.ai_configuration import ProviderVerification
from src.schemas.ai_ollama import OllamaVerificationReport
from src.schemas.ai_runtime import AIRuntimeConfiguration
from src.services.ai.common import utc_now
from src.services.ai.review_rules import fingerprint


def runtime_fingerprint(config: AIRuntimeConfiguration) -> str:
    data = config.model_dump(mode="json")
    data["required_capabilities"] = sorted(data["required_capabilities"])
    return fingerprint(data)


def verify_local(
    config: AIRuntimeConfiguration, report: OllamaVerificationReport
) -> ProviderVerification:
    get_ai_provider_registry().require_enabled(AIProvider.OLLAMA)
    roles = {
        AIConfigurationCode.EMBEDDINGS: "embeddings",
        AIConfigurationCode.DOCUMENT_EXTRACTION: "document_extraction",
    }
    item = next(
        (
            entry
            for entry in report.models
            if entry.role == roles.get(config.code)
            and entry.expected_model == config.model
        ),
        None,
    )
    if (
        config.provider != AIProvider.OLLAMA
        or not report.health.available
        or item is None
        or not item.installed
        or not item.compatible
        or not item.digest
    ):
        raise AIConfigurationError("Modelo local ausente o incompatible.")
    return ProviderVerification(
        provider=config.provider,
        model=config.model,
        checked_at=report.checked_at,
        fingerprint=runtime_fingerprint(config),
        model_digest=item.digest,
    )


async def verify_google(
    config: AIRuntimeConfiguration, client: GeminiClient
) -> ProviderVerification:
    if config.provider != AIProvider.GOOGLE:
        raise AIConfigurationError("Proveedor incompatible.")
    await client.verify_model(config.model)
    return ProviderVerification(
        provider=config.provider,
        model=config.model,
        checked_at=utc_now(),
        fingerprint=runtime_fingerprint(config),
    )
