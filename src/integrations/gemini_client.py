"""Application-scoped Gemini Developer API transport."""

import asyncio
from typing import TYPE_CHECKING, Any

from src.ai.configuration.registry import (
    AIProviderRegistry,
)
from src.ai.configuration.settings import AISettings
from src.ai.exceptions import (
    AIClientClosedError,
    AIClientInitializationError,
    AIConfigurationError,
    AIMissingCredentialsError,
    AIPolicyViolationError,
    AIProviderResponseError,
)
from src.ai.providers.gemini.errors import (
    translate_gemini_error,
)
from src.ai.providers.gemini.request_adapter import (
    GeminiRequestAdapter,
)
from src.enums import AICapability, AIProvider
from src.schemas.ai_generation import GenerationRequest

if TYPE_CHECKING:
    from google import genai
    from google.genai.interactions import Interaction


def _new_client(
    settings: AISettings,
) -> "genai.Client":
    from google import genai
    from google.genai import types

    key = settings.gemini_api_key

    if key is None or not key.get_secret_value().strip():
        raise AIMissingCredentialsError(
            "Falta la credencial de Gemini."
        )

    return genai.Client(
        enterprise=False,

        api_key=key.get_secret_value().strip(),

        http_options=types.HttpOptions(
            base_url=(
                "https://generativelanguage.googleapis.com"
            ),

            api_version=settings.gemini_api_version,

            timeout=settings.ai_default_timeout_ms,

            retry_options=types.HttpRetryOptions(
                attempts=1
            ),
        ),
    )


class GeminiClient:
    def __init__(
        self,
        settings: AISettings,
    ):
        self._settings = settings

        self._registry = AIProviderRegistry(
            settings
        )

        self._request_adapter = GeminiRequestAdapter()

        self._client: genai.Client | None = None

        self._closed = False

    def _get_client(self) -> "genai.Client":
        if self._closed:
            raise AIClientClosedError(
                "El cliente Gemini está cerrado."
            )

        self._registry.require_enabled(
            AIProvider.GOOGLE
        )

        if not self._settings.ai_anonymize_inputs:
            raise AIPolicyViolationError(
                "Gemini requiere entradas anonimizadas."
            )

        if self._client is None:
            try:
                self._client = _new_client(
                    self._settings
                )

            except AIMissingCredentialsError:
                raise

            except Exception:
                raise AIClientInitializationError(
                    "No se pudo iniciar Gemini."
                ) from None

        return self._client

    def _validate_request(
        self,
        request: GenerationRequest,
    ) -> None:
        if request.provider != AIProvider.GOOGLE:
            raise AIConfigurationError(
                "La solicitud pertenece a otro proveedor."
            )

        self._registry.require_capability(
            AIProvider.GOOGLE,
            request.model,
            AICapability.TEXT_GENERATION,
        )

        if request.output_schema is not None:
            self._registry.require_capability(
                AIProvider.GOOGLE,
                request.model,
                AICapability.STRUCTURED_OUTPUT,
            )

    async def create_interaction(
        self,
        request: GenerationRequest,
        *,
        response_format: dict[str, Any] | None = None,
    ) -> "Interaction":
        from google.genai.interactions import Interaction

        self._validate_request(request)

        payload = self._request_adapter.build(
            request
        )

        if request.output_schema is not None:
            expected_format = payload["response_format"]

            if response_format != expected_format:
                raise AIConfigurationError(
                    "El formato de respuesta no corresponde "
                    "al esquema autorizado."
                )

        elif response_format is not None:
            raise AIConfigurationError(
                "La solicitud no admite un esquema adicional."
            )

        client = self._get_client()

        timeout_seconds = request.timeout_ms / 1000

        try:
            async with asyncio.timeout(
                timeout_seconds
            ):
                interaction = await client.aio.interactions.create(
                    **payload,
                    timeout=timeout_seconds,
                )

                if not isinstance(interaction, Interaction):
                    raise AIConfigurationError(
                        "La respuesta en streaming no es compatible."
                    )

                return interaction

        except Exception as error:
            failure = translate_gemini_error(error)

        raise failure

    async def verify_model(self, name: str) -> None:
        """Check model visibility and generation support using metadata only."""
        self._registry.get_model(AIProvider.GOOGLE, name)
        client = self._get_client()
        try:
            async with asyncio.timeout(self._settings.ai_default_timeout_ms / 1000):
                model = await client.aio.models.get(model=name)
        except Exception:
            raise AIProviderResponseError(
                "No se pudo verificar el modelo Gemini."
            ) from None
        if (model.name or "").removeprefix(
            "models/"
        ) != name or "generateContent" not in (model.supported_actions or []):
            raise AIConfigurationError("El modelo Gemini no admite generación.")

    async def count_tokens(
        self,
        request: GenerationRequest,
    ) -> int:
        self._validate_request(request)

        client = self._get_client()

        # La Developer API no permite pasar system_instruction
        # en la configuración específica de count_tokens.
        contents = (
            f"{request.system_instruction}\n\n"
            f"{request.input_text}"
        )

        timeout_seconds = request.timeout_ms / 1000

        try:
            async with asyncio.timeout(
                timeout_seconds
            ):
                result = await client.aio.models.count_tokens(
                    model=request.model,
                    contents=contents,
                )

        except Exception as error:
            failure = translate_gemini_error(error)

        else:
            total = getattr(
                result,
                "total_tokens",
                None,
            )

            if not isinstance(total, int) or total < 0:
                raise AIProviderResponseError(
                    "Gemini no devolvió un conteo válido."
                )

            return total

        raise failure

    async def aclose(self) -> None:
        self._closed = True

        client, self._client = self._client, None

        if client is not None:
            try:
                await client.aio.aclose()

            finally:
                client.close()
