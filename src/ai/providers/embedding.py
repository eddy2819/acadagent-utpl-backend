"""Contract for vector providers, independent from chat generation."""

from typing import Protocol

from src.enums import AIProvider
from src.schemas.ai_embedding import EmbeddingBatch
from src.schemas.ai_runtime import AIRuntimeConfiguration


class EmbeddingProvider(Protocol):
    @property
    def provider(self) -> AIProvider: ...

    async def embed_batch(
        self, texts: tuple[str, ...], *, configuration: AIRuntimeConfiguration
    ) -> EmbeddingBatch: ...
