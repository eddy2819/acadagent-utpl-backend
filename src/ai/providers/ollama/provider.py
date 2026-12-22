"""Local Ollama implementation of the generative provider contract."""

from time import perf_counter

from src.ai.configuration.settings import AISettings
from src.ai.exceptions import (
    AIConfigurationError,
    AIProviderDisabledError,
    AIProviderError,
    AIUnsupportedCapabilityError,
)
from src.ai.execution.concurrency import AIConcurrencyController
from src.ai.providers.ollama.execution import OllamaExecutor
from src.ai.providers.ollama.request_adapter import (
    OllamaRequestAdapter,
)
from src.ai.providers.ollama.response_adapter import (
    OllamaResponseAdapter,
)
from src.enums import AIProvider
from src.integrations.ollama_client import OllamaClient
from src.schemas.ai_generation import (
    GenerationRequest,
    GenerationResponse,
)
from src.services.ai.ollama_service import OllamaService


class OllamaProvider:
    def __init__(
        self,
        *,
        client: OllamaClient,
        settings: AISettings,
        concurrency: AIConcurrencyController,
    ):
        self._client = client
        self._executor = OllamaExecutor(settings, concurrency)
        self._models = OllamaService(client=client, settings=settings)

        self._settings = settings

        self._request_adapter = OllamaRequestAdapter(settings)

        self._response_adapter = OllamaResponseAdapter()

    @property
    def provider(self) -> AIProvider:
        return AIProvider.OLLAMA

    def _ensure_enabled(self) -> None:
        if not self._settings.ollama_enabled:
            raise AIProviderDisabledError(
                "El proveedor local Ollama estÃƒÂ¡ deshabilitado."
            )

    def _validate_provider(
        self,
        request: GenerationRequest,
    ) -> None:
        if request.provider != self.provider:
            raise AIConfigurationError(
                "La solicitud no corresponde al proveedor Ollama."
            )

    @staticmethod
    def _elapsed_ms(
        started: float,
    ) -> int:
        return int((perf_counter() - started) * 1000)

    async def generate(
        self,
        request: GenerationRequest,
    ) -> GenerationResponse:
        if request.output_schema is not None:
            return await self.generate_structured(request)

        return await self._generate(request)

    async def generate_structured(
        self,
        request: GenerationRequest,
    ) -> GenerationResponse:
        if request.output_schema is None:
            raise AIConfigurationError(
                "La generaciÃƒÂ³n estructurada requiere un esquema de salida."
            )

        return await self._generate(request)

    async def _generate(
        self,
        request: GenerationRequest,
    ) -> GenerationResponse:
        self._ensure_enabled()

        self._validate_provider(request)

        native_request = self._request_adapter.build(request)

        started = perf_counter()
        result = await self._executor.run(
            lambda: self._client.chat(
                native_request,
                timeout_ms=min(
                    request.timeout_ms, self._settings.ai_document_timeout_ms
                ),
            ),
            verify=self._models.ensure_chat_model,
            max_retries=request.max_retries,
        )

        try:
            return self._response_adapter.normalize(
                request=request,
                payload=result.payload,
                latency_ms=self._elapsed_ms(started),
                attempts=result.attempts,
                queue_wait_ms=result.queue_wait_ms,
                retry_wait_ms=result.retry_wait_ms,
            )
        except AIProviderError as error:
            error.attempts = result.attempts
            raise

    def estimate_input_tokens(
        self,
        request: GenerationRequest,
    ) -> int:
        self._validate_provider(request)

        self._request_adapter.validate_request(request)

        return self._request_adapter.estimate_input_tokens(request)

    async def count_tokens(
        self,
        request: GenerationRequest,
    ) -> int:
        self._ensure_enabled()

        self._validate_provider(request)

        raise AIUnsupportedCapabilityError(
            "El conteo exacto previo requiere un "
            "tokenizador compatible con el modelo local. "
            "Utiliza estimate_input_tokens para estimaciones."
        )

    async def aclose(self) -> None:
        await self._client.aclose()
