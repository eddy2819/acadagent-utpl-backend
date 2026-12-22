"""Ollama embedding batches using the shared local client and semaphore."""

from pydantic import ValidationError

from src.ai.configuration.registry import AIProviderRegistry
from src.ai.configuration.settings import AISettings
from src.ai.exceptions import AIConfigurationError, OllamaInvalidResponseError
from src.ai.execution.concurrency import AIConcurrencyController
from src.ai.providers.ollama.execution import OllamaExecutor
from src.enums import AIConfigurationCode, AIExecutionMode, AIProvider
from src.integrations.ollama_client import OllamaClient
from src.schemas.ai_embedding import EmbeddingBatch
from src.schemas.ai_runtime import AIRuntimeConfiguration
from src.services.ai.ollama_service import OllamaService


class OllamaEmbeddingProvider:
    provider = AIProvider.OLLAMA

    def __init__(
        self,
        *,
        client: OllamaClient,
        settings: AISettings,
        concurrency: AIConcurrencyController,
    ):
        self._client = client
        self._settings = settings
        self._registry = AIProviderRegistry(settings)
        self._models = OllamaService(client=client, settings=settings)
        self._executor = OllamaExecutor(settings, concurrency)

    async def embed_batch(
        self, texts: tuple[str, ...], *, configuration: AIRuntimeConfiguration
    ) -> EmbeddingBatch:
        self._registry.require_enabled(self.provider)
        if (
            configuration.code != AIConfigurationCode.EMBEDDINGS
            or configuration.provider != self.provider
            or configuration.mode != AIExecutionMode.LOCAL
            or configuration.model != self._settings.ollama_embedding_model
            or configuration.embedding is None
            or not 1 <= len(texts) <= configuration.embedding.batch_size
        ):
            raise AIConfigurationError(
                "Configuración o lote de embeddings incompatible."
            )

        dimension = self._registry.get_model(
            self.provider, configuration.model
        ).dimension
        if dimension is None:
            raise AIConfigurationError("Falta la dimensión del modelo de embeddings.")

        result = await self._executor.run(
            lambda: self._client.embed(texts, timeout_ms=configuration.timeout_ms),
            verify=self._models.ensure_embedding_model,
            max_retries=configuration.max_retries,
        )
        payload = result.payload
        vectors = payload.get("embeddings")
        if (
            payload.get("model") != configuration.model
            or not isinstance(vectors, list)
            or len(vectors) != len(texts)
            or any(not isinstance(v, list) or len(v) != dimension for v in vectors)
        ):
            raise self._invalid_response(result.attempts)
        try:
            return EmbeddingBatch(
                vectors=vectors,
                dimension=dimension,
                input_tokens=payload.get("prompt_eval_count"),
                attempts=result.attempts,
                queue_wait_ms=result.queue_wait_ms,
                retry_wait_ms=result.retry_wait_ms,
            )
        except (ValidationError, OverflowError):
            raise self._invalid_response(result.attempts) from None

    @staticmethod
    def _invalid_response(attempts: int) -> OllamaInvalidResponseError:
        error = OllamaInvalidResponseError(
            "Modelo, cantidad, dimensión o valores de embeddings inválidos."
        )
        error.attempts = attempts
        return error
