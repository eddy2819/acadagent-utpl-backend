"""Generate ordered local embeddings using one published configuration per job."""

import asyncio
from collections.abc import Sequence
from time import perf_counter
from uuid import UUID

from sqlalchemy.orm import Session, sessionmaker

from src.ai.configuration.resolver import AIConfigurationResolver
from src.ai.configuration.settings import AISettings
from src.ai.exceptions import (
    AIConfigurationError,
    AIExecutionDeadlineError,
    AIProviderDisabledError,
    AIProviderResponseError,
)
from src.ai.providers.embedding import EmbeddingProvider
from src.enums import AIExecutionMode
from src.schemas.ai_embedding import EmbeddingRequest, EmbeddingResult, Vector
from src.schemas.ai_runtime import AIRuntimeConfiguration


class AIEmbeddingService:
    """Internal API for already authorized fragments. No remote fallback."""

    def __init__(
        self,
        *,
        sessions: sessionmaker[Session],
        provider: EmbeddingProvider,
        settings: AISettings,
    ):
        self._sessions = sessions
        self._provider = provider
        self._settings = settings

    def _resolve(self, execution_id: UUID | None) -> AIRuntimeConfiguration:
        if execution_id is None:
            with self._sessions() as db:
                return AIConfigurationResolver(db).resolve_embeddings()
        with self._sessions.begin() as db:
            return AIConfigurationResolver(db).resolve_embeddings(
                execution_id=execution_id
            )

    async def embed_one(
        self, text: str, *, execution_id: UUID | None = None
    ) -> EmbeddingResult:
        return await self.embed_many((text,), execution_id=execution_id)

    async def embed_many(
        self, texts: Sequence[str], *, execution_id: UUID | None = None
    ) -> EmbeddingResult:
        if isinstance(texts, (str, bytes)):
            raise ValueError("Para un único texto utiliza embed_one().")
        request = EmbeddingRequest(texts=tuple(texts))
        if not self._settings.local_available:
            raise AIProviderDisabledError("El procesamiento local está deshabilitado.")

        started = perf_counter()
        try:
            async with asyncio.timeout(self._settings.ai_execution_timeout_ms / 1000):
                config = await asyncio.to_thread(self._resolve, execution_id)
                return await self._generate(request, config, started)
        except TimeoutError:
            raise AIExecutionDeadlineError(
                "Se agotó el plazo de vectorización."
            ) from None

    async def _generate(
        self, request: EmbeddingRequest, config: AIRuntimeConfiguration, started: float
    ) -> EmbeddingResult:
        if (
            config.provider != self._provider.provider
            or config.mode != AIExecutionMode.LOCAL
            or config.embedding is None
        ):
            raise AIConfigurationError("El perfil de embeddings debe ser local.")
        size = min(config.embedding.batch_size, self._settings.ai_embedding_batch_size)
        vectors: list[Vector] = []
        dimension = None
        tokens: int | None = 0
        batches = attempts = queue_ms = retry_ms = 0
        for start in range(0, len(request.texts), size):
            texts = request.texts[start : start + size]
            batch = await self._provider.embed_batch(texts, configuration=config)
            if dimension is None:
                dimension = batch.dimension
            if batch.dimension != dimension or len(batch.vectors) != len(texts):
                raise AIProviderResponseError(
                    "El lote no coincide con el perfil vectorial."
                )
            vectors.extend(batch.vectors)
            tokens = (
                tokens + batch.input_tokens
                if tokens is not None and batch.input_tokens is not None
                else None
            )
            attempts += batch.attempts
            queue_ms += batch.queue_wait_ms
            retry_ms += batch.retry_wait_ms
            batches += 1

        if dimension is None:
            raise AIProviderResponseError("No se generaron embeddings.")
        return EmbeddingResult(
            vectors=tuple(vectors),
            dimension=dimension,
            input_tokens=tokens,
            model=config.model,
            model_version=config.model_version,
            configuration_version=config.version,
            provider=config.provider,
            batches=batches,
            attempts=attempts,
            queue_wait_ms=queue_ms,
            retry_wait_ms=retry_ms,
            latency_ms=int((perf_counter() - started) * 1000),
        )
