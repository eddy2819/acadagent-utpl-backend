"""Supported providers, models and capabilities."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from src.enums import (
    AICapability,
    AIExecutionMode,
    AIModelType,
    AIProvider,
)


@dataclass(frozen=True, slots=True)
class ModelDefinition:
    provider: AIProvider

    name: str

    model_type: AIModelType

    capabilities: frozenset[AICapability]
    dimension: int | None = None

    def supports(
        self,
        capability: AICapability,
    ) -> bool:
        return capability in self.capabilities


@dataclass(frozen=True, slots=True)
class ProviderDefinition:
    provider: AIProvider

    mode: AIExecutionMode

    requires_credentials: bool


PROVIDER_DEFINITIONS: Mapping[
    AIProvider,
    ProviderDefinition,
] = MappingProxyType(
    {
        AIProvider.GOOGLE: ProviderDefinition(
            provider=AIProvider.GOOGLE,
            mode=AIExecutionMode.CLOUD,
            requires_credentials=True,
        ),

        AIProvider.OLLAMA: ProviderDefinition(
            provider=AIProvider.OLLAMA,
            mode=AIExecutionMode.LOCAL,
            requires_credentials=False,
        ),
    }
)


GEMINI_CAPABILITIES = frozenset(
    {
        AICapability.TEXT_GENERATION,
        AICapability.STRUCTURED_OUTPUT,
        AICapability.TOOL_CALLING,
    }
)


DOCUMENT_CAPABILITIES = frozenset(
    {
        AICapability.TEXT_GENERATION,
        AICapability.STRUCTURED_OUTPUT,
        AICapability.DOCUMENT_EXTRACTION,
    }
)


EMBEDDING_CAPABILITIES = frozenset(
    {
        AICapability.EMBEDDINGS,
    }
)


MODEL_DEFINITIONS: tuple[ModelDefinition, ...] = (
    ModelDefinition(
        provider=AIProvider.GOOGLE,
        name="gemini-3.5-flash-lite",
        model_type=AIModelType.GENERATIVE,
        capabilities=GEMINI_CAPABILITIES,
    ),

    ModelDefinition(
        provider=AIProvider.GOOGLE,
        name="gemini-3.8-flash",
        model_type=AIModelType.GENERATIVE,
        capabilities=GEMINI_CAPABILITIES,
    ),

    ModelDefinition(
        provider=AIProvider.OLLAMA,
        name="qwen3:4b",
        model_type=AIModelType.GENERATIVE,
        capabilities=DOCUMENT_CAPABILITIES,
    ),

    ModelDefinition(
        provider=AIProvider.OLLAMA,
        name="qwen3-embedding:0.6b",
        model_type=AIModelType.EMBEDDING,
        capabilities=EMBEDDING_CAPABILITIES,
        dimension=1024,
    ),
)
