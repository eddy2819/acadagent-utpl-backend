"""Provider-independent interface for already authorized generation requests."""

from typing import Protocol, runtime_checkable

from src.enums import AIProvider
from src.schemas.ai_generation import GenerationRequest, GenerationResponse


@runtime_checkable
class GenerativeProvider(Protocol):
    @property
    def provider(self) -> AIProvider: ...

    async def generate(self, request: GenerationRequest) -> GenerationResponse: ...

    async def generate_structured(
        self, request: GenerationRequest
    ) -> GenerationResponse: ...

    async def count_tokens(self, request: GenerationRequest) -> int: ...

    async def aclose(self) -> None: ...
