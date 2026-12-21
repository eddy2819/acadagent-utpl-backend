"""Central registry of supported AI providers and models."""

from collections.abc import Iterable
from functools import lru_cache
from types import MappingProxyType

from src.ai.configuration.capabilities import (
    MODEL_DEFINITIONS,
    PROVIDER_DEFINITIONS,
    ModelDefinition,
    ProviderDefinition,
)
from src.ai.configuration.settings import AISettings

from src.ai.exceptions import (
    AIConfigurationError,
    AIMissingCredentialsError,
    AIModelNotFoundError,
    AIProviderDisabledError,
    AIProviderNotFoundError,
    AIUnsupportedCapabilityError,
)

from src.config import get_settings

from src.enums import (
    AICapability,
    AIExecutionMode,
    AIProvider,
    AIProviderStatus,
)

from src.schemas.ai_provider import (
    AIModelRead,
    AIProviderListRead,
    AIProviderRead,
)


class AIProviderRegistry:
    def __init__(
        self,
        settings: AISettings,
        models: Iterable[ModelDefinition] = MODEL_DEFINITIONS,
    ):
        self._settings = settings

        registered_models = {}

        for model in models:
            key = (
                model.provider,
                model.name,
            )

            if key in registered_models:
                raise AIConfigurationError(
                    f"Modelo duplicado: {model.name}."
                )

            if model.provider not in PROVIDER_DEFINITIONS:
                raise AIProviderNotFoundError(
                    f"Proveedor desconocido: {model.provider}."
                )

            registered_models[key] = model

        self._models = MappingProxyType(
            registered_models
        )

    def get_provider(
        self,
        provider: AIProvider,
    ) -> ProviderDefinition:
        definition = PROVIDER_DEFINITIONS.get(
            provider
        )

        if definition is None:
            raise AIProviderNotFoundError(
                f"Proveedor no registrado: {provider}."
            )

        return definition

    def get_model(
        self,
        provider: AIProvider,
        model_name: str,
    ) -> ModelDefinition:
        self.get_provider(provider)

        model = self._models.get(
            (provider, model_name)
        )

        if model is None:
            raise AIModelNotFoundError(
                f"Modelo no registrado para "
                f"{provider.value}: {model_name}."
            )

        return model

    def get_status(
        self,
        provider: AIProvider,
    ) -> AIProviderStatus:
        definition = self.get_provider(provider)

        if not self._settings.ai_enabled:
            return AIProviderStatus.DISABLED

        if definition.mode == AIExecutionMode.CLOUD:
            if not self._settings.ai_cloud_enabled:
                return AIProviderStatus.DISABLED

            if provider == AIProvider.GOOGLE:
                if not self._settings.has_gemini_credentials:
                    return (
                        AIProviderStatus.MISSING_CREDENTIALS
                    )

        if definition.mode == AIExecutionMode.LOCAL:
            if not self._settings.ai_local_enabled:
                return AIProviderStatus.DISABLED

            if not self._settings.ollama_url.strip():
                return (
                    AIProviderStatus.INVALID_CONFIGURATION
                )

        return AIProviderStatus.CONFIGURED

    def require_enabled(
        self,
        provider: AIProvider,
    ) -> ProviderDefinition:
        definition = self.get_provider(provider)

        status = self.get_status(provider)

        if status == AIProviderStatus.DISABLED:
            raise AIProviderDisabledError(
                f"Proveedor deshabilitado: {provider.value}."
            )

        if status == AIProviderStatus.MISSING_CREDENTIALS:
            raise AIMissingCredentialsError(
                f"Faltan credenciales para {provider.value}."
            )

        if status != AIProviderStatus.CONFIGURED:
            raise AIConfigurationError(
                f"Configuración inválida para "
                f"{provider.value}."
            )

        return definition

    def require_capability(
        self,
        provider: AIProvider,
        model_name: str,
        capability: AICapability,
    ) -> ModelDefinition:
        model = self.get_model(
            provider,
            model_name,
        )

        if not model.supports(capability):
            raise AIUnsupportedCapabilityError(
                f"El modelo {model_name} no admite "
                f"la capacidad {capability.value}."
            )

        return model

    def list_models(
        self,
        provider: AIProvider,
    ) -> tuple[ModelDefinition, ...]:
        self.get_provider(provider)

        return tuple(
            model
            for model in self._models.values()
            if model.provider == provider
        )

    def describe_provider(
        self,
        provider: AIProvider,
    ) -> AIProviderRead:
        definition = self.get_provider(provider)

        models = tuple(
            AIModelRead(
                name=model.name,
                model_type=model.model_type,
                capabilities=tuple(
                    sorted(
                        model.capabilities,
                        key=lambda item: item.value,
                    )
                ),
            )

            for model in self.list_models(provider)
        )

        return AIProviderRead(
            provider=provider,
            mode=definition.mode,
            status=self.get_status(provider),
            requires_credentials=(
                definition.requires_credentials
            ),
            models=models,
        )

    def list_providers(self) -> AIProviderListRead:
        providers = tuple(
            self.describe_provider(provider)
            for provider in PROVIDER_DEFINITIONS
        )

        return AIProviderListRead(
            total=len(providers),
            items=providers,
        )


@lru_cache
def get_ai_provider_registry() -> AIProviderRegistry:
    return AIProviderRegistry(
        settings=get_settings()
    )
