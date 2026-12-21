"""Application-scoped, stateless Gemini Developer API transport."""

import asyncio
from typing import TYPE_CHECKING

from src.ai.configuration.registry import AIProviderRegistry
from src.ai.configuration.settings import AISettings
from src.ai.exceptions import (
    AIClientClosedError,
    AIClientInitializationError,
    AIConfigurationError,
    AIMissingCredentialsError,
    AIPolicyViolationError,
    AIProviderAuthenticationError,
    AIProviderError,
    AIProviderRateLimitError,
    AIProviderTimeoutError,
)
from src.enums import AICapability, AIProvider
from src.schemas.ai_generation import GenerationRequest

if TYPE_CHECKING:
    from google import genai
    from google.genai.interactions import Interaction


def _new_client(settings: AISettings) -> "genai.Client":
    from google import genai
    from google.genai import types

    key = settings.gemini_api_key
    if key is None or not key.get_secret_value().strip():
        raise AIMissingCredentialsError("Falta la credencial de Gemini.")
    return genai.Client(
        enterprise=False,
        api_key=key.get_secret_value().strip(),
        http_options=types.HttpOptions(
            base_url="https://generativelanguage.googleapis.com",
            api_version=settings.gemini_api_version,
            timeout=settings.ai_default_timeout_ms,
            # The workflow owns retries and the audit record for each attempt.
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )


def _safe_failure(error: Exception) -> AIProviderError:
    status = getattr(error, "status_code", None)
    if not isinstance(status, int):
        status = None
    if status in (401, 403):
        return AIProviderAuthenticationError(
            "Gemini rechazó el acceso.", status_code=status
        )
    if status == 429:
        return AIProviderRateLimitError(
            "Se alcanzó el límite de Gemini.", status_code=status
        )
    if (
        isinstance(error, TimeoutError)
        or status in (408, 504)
        or type(error).__name__ == "APITimeoutError"
    ):
        return AIProviderTimeoutError(
            "Gemini excedió el tiempo permitido.", status_code=status
        )
    return AIProviderError("Falló la solicitud a Gemini.", status_code=status)


class GeminiClient:
    """One instance per ASGI lifespan. Use only after policy resolution."""

    def __init__(self, settings: AISettings):
        self._settings = settings
        self._registry = AIProviderRegistry(settings)
        self._client: genai.Client | None = None
        self._closed = False

    def _get_client(self) -> "genai.Client":
        if self._closed:
            raise AIClientClosedError("El cliente Gemini está cerrado.")
        self._registry.require_enabled(AIProvider.GOOGLE)
        if not self._settings.ai_anonymize_inputs:
            raise AIPolicyViolationError("Gemini requiere entradas anonimizadas.")
        # No await during construction: concurrent tasks share the same client.
        if self._client is None:
            try:
                self._client = _new_client(self._settings)
            except AIMissingCredentialsError:
                raise
            except Exception:
                raise AIClientInitializationError(
                    "No se pudo iniciar Gemini."
                ) from None
        return self._client

    async def create_interaction(
        self, request: GenerationRequest, *, response_format: dict | None = None
    ) -> "Interaction":
        """Send an already prepared request. Schema conversion belongs to the adapter."""
        if request.provider != AIProvider.GOOGLE:
            raise AIConfigurationError("La solicitud pertenece a otro proveedor.")
        self._registry.require_capability(
            AIProvider.GOOGLE, request.model, AICapability.TEXT_GENERATION
        )
        if request.output_schema is not None:
            self._registry.require_capability(
                AIProvider.GOOGLE, request.model, AICapability.STRUCTURED_OUTPUT
            )
            if (
                not response_format
                or response_format.get("mime_type") != "application/json"
                or not isinstance(response_format.get("schema"), dict)
            ):
                raise AIConfigurationError("Se requiere un esquema adaptado a Gemini.")
        client = self._get_client()
        generation: dict[str, int | float] = {
            "max_output_tokens": request.max_output_tokens
        }
        if request.temperature is not None:
            generation["temperature"] = request.temperature
        options = (
            {"response_format": response_format} if response_format is not None else {}
        )
        seconds = request.timeout_ms / 1000
        try:
            async with asyncio.timeout(seconds):
                return await client.aio.interactions.create(
                    model=request.model,
                    input=request.input_text,
                    system_instruction=request.system_instruction,
                    generation_config=generation,
                    timeout=seconds,
                    store=False,
                    automatic_continuation=False,
                    **options,
                )
        except Exception as error:
            # SDK exceptions may include request bodies or headers.
            failure = _safe_failure(error)
        raise failure

    async def aclose(self) -> None:
        self._closed = True
        client, self._client = self._client, None
        if client is not None:
            try:
                await client.aio.aclose()
            finally:
                client.close()
