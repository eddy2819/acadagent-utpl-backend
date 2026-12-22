"""Application-scoped generative provider registry."""

from src.ai.exceptions import (
    AIConfigurationError,
    AIProviderNotFoundError,
)
from src.ai.providers.base import GenerativeProvider
from src.enums import AIProvider


class GenerativeProviderFactory:
    def __init__(self):
        self._providers: dict[
            AIProvider,
            GenerativeProvider,
        ] = {}

        self._closed = False

    def register(
        self,
        provider: GenerativeProvider,
    ) -> None:
        if self._closed:
            raise AIConfigurationError(
                "El registro de proveedores está cerrado."
            )

        if provider.provider in self._providers:
            raise AIConfigurationError(
                f"El proveedor {provider.provider.value} "
                "ya está registrado."
            )

        self._providers[provider.provider] = provider

    def get(
        self,
        provider: AIProvider,
    ) -> GenerativeProvider:
        if self._closed:
            raise AIConfigurationError(
                "El registro de proveedores está cerrado."
            )

        implementation = self._providers.get(
            provider
        )

        if implementation is None:
            raise AIProviderNotFoundError(
                f"No existe una implementación "
                f"para {provider.value}."
            )

        return implementation

    def registered_providers(
        self,
    ) -> tuple[AIProvider, ...]:
        return tuple(
            self._providers.keys()
        )

    async def aclose(self) -> None:
        if self._closed:
            return

        self._closed = True

        failures = []

        for provider in self._providers.values():
            try:
                await provider.aclose()

            except Exception as error:
                failures.append(error)

        self._providers.clear()

        if failures:
            raise AIConfigurationError(
                "No se pudieron cerrar todos "
                "los proveedores de IA."
            ) from None
