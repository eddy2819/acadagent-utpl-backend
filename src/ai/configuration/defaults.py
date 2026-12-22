"""Default AI configurations for AcadAgent UTPL."""

from collections.abc import Mapping
from functools import lru_cache
from types import MappingProxyType

from src.ai.configuration.registry import (
    AIProviderRegistry,
    get_ai_provider_registry,
)
from src.ai.configuration.settings import AISettings
from src.ai.configuration.validators import (
    REQUIRED_ROLE_CAPABILITIES,
    AIConfigurationValidator,
)
from src.ai.exceptions import (
    AIConfigurationError,
    AIConfigurationNotFoundError,
)
from src.config import get_settings
from src.enums import (
    AIConfigurationCode,
    AIModelType,
    AIProvider,
)
from src.schemas.ai_configuration import (
    AIConfigurationRecord,
)
from src.schemas.ai_runtime import (
    AIGovernanceConfiguration,
    AIRuntimeConfiguration,
    EmbeddingParameters,
    GenerationParameters,
    RAGRuntimeConfiguration,
)


class AIDefaultConfigurationFactory:
    def __init__(
        self,
        settings: AISettings,
        registry: AIProviderRegistry,
    ):
        self.settings = settings

        self.registry = registry

        self.validator = AIConfigurationValidator(
            registry
        )

    def _generative(
        self,
        *,
        code: AIConfigurationCode,
        provider: AIProvider,
        model: str,
        timeout_ms: int,
        max_output_tokens: int,
    ) -> AIRuntimeConfiguration:
        provider_definition = self.registry.get_provider(
            provider
        )

        configuration = AIRuntimeConfiguration(
            code=code,

            version=1,

            provider=provider,

            mode=provider_definition.mode,

            model=model,

            model_version=model,

            model_type=AIModelType.GENERATIVE,

            required_capabilities=(
                REQUIRED_ROLE_CAPABILITIES[code]
            ),

            timeout_ms=timeout_ms,

            max_retries=self.settings.ai_max_retries,

            generation=GenerationParameters(
                max_output_tokens=max_output_tokens,
                structured_output=True,
            ),
        )

        return self.validator.validate(
            configuration
        )

    def orchestrator(self) -> AIRuntimeConfiguration:
        return self._generative(
            code=AIConfigurationCode.ORCHESTRATOR,

            provider=AIProvider(
                self.settings.ai_orchestrator_provider
            ),

            model=self.settings.ai_orchestrator_model,

            timeout_ms=(
                self.settings.ai_orchestrator_timeout_ms
            ),

            max_output_tokens=(
                self.settings
                .ai_orchestrator_max_output_tokens
            ),
        )

    def orchestrator_review(self) -> AIRuntimeConfiguration:
        return self._generative(
            code=AIConfigurationCode.ORCHESTRATOR_REVIEW,
            provider=AIProvider(self.settings.ai_orchestrator_review_provider),
            model=self.settings.ai_orchestrator_review_model,
            timeout_ms=self.settings.ai_orchestrator_review_timeout_ms,
            max_output_tokens=self.settings.ai_orchestrator_review_max_output_tokens,
        )

    def orchestrator_final_review(self) -> AIRuntimeConfiguration:
        return self._generative(
            code=AIConfigurationCode.ORCHESTRATOR_FINAL_REVIEW,
            provider=AIProvider(self.settings.ai_orchestrator_final_review_provider),
            model=self.settings.ai_orchestrator_final_review_model,
            timeout_ms=self.settings.ai_orchestrator_final_review_timeout_ms,
            max_output_tokens=self.settings.ai_orchestrator_final_review_max_output_tokens,
        )

    def homologation(self) -> AIRuntimeConfiguration:
        return self._generative(
            code=AIConfigurationCode.HOMOLOGATION,

            provider=AIProvider(
                self.settings.ai_homologation_provider
            ),

            model=self.settings.ai_homologation_model,

            timeout_ms=(
                self.settings.ai_homologation_timeout_ms
            ),

            max_output_tokens=(
                self.settings
                .ai_homologation_max_output_tokens
            ),
        )

    def tic_validation(self) -> AIRuntimeConfiguration:
        return self._generative(
            code=AIConfigurationCode.TIC_VALIDATION,

            provider=AIProvider(
                self.settings.ai_tic_provider
            ),

            model=self.settings.ai_tic_model,

            timeout_ms=(
                self.settings.ai_tic_timeout_ms
            ),

            max_output_tokens=(
                self.settings.ai_tic_max_output_tokens
            ),
        )

    def document_extraction(self) -> AIRuntimeConfiguration:
        return self._generative(
            code=AIConfigurationCode.DOCUMENT_EXTRACTION,

            provider=AIProvider(
                self.settings.ai_document_provider
            ),

            model=self.settings.ollama_chat_model,

            timeout_ms=(
                self.settings.ai_document_timeout_ms
            ),

            max_output_tokens=(
                self.settings.ai_document_max_output_tokens
            ),
        )

    def embeddings(self) -> AIRuntimeConfiguration:
        provider = AIProvider(
            self.settings.ai_embedding_provider
        )

        provider_definition = self.registry.get_provider(
            provider
        )

        model = self.settings.ollama_embedding_model

        configuration = AIRuntimeConfiguration(
            code=AIConfigurationCode.EMBEDDINGS,

            version=1,

            provider=provider,

            mode=provider_definition.mode,

            model=model,

            model_version=model,

            model_type=AIModelType.EMBEDDING,

            required_capabilities=(
                REQUIRED_ROLE_CAPABILITIES[
                    AIConfigurationCode.EMBEDDINGS
                ]
            ),

            timeout_ms=(
                self.settings.ai_embedding_timeout_ms
            ),

            max_retries=self.settings.ai_max_retries,

            embedding=EmbeddingParameters(
                batch_size=(
                    self.settings.ai_embedding_batch_size
                ),
            ),
        )

        return self.validator.validate(
            configuration
        )

    def rag(self) -> RAGRuntimeConfiguration:
        return RAGRuntimeConfiguration(
            enabled=self.settings.rag_enabled,

            top_k=self.settings.rag_top_k,

            chunk_size=self.settings.rag_chunk_size,

            chunk_overlap=self.settings.rag_chunk_overlap,

            preprocessing_version=(
                self.settings.rag_preprocessing_version
            ),
        )

    def governance(self) -> AIGovernanceConfiguration:
        return AIGovernanceConfiguration(
            supervision=self.settings.supervision(),
            execution_limits=self.settings.execution_limits(),
            anonymize_inputs=(
                self.settings.ai_anonymize_inputs
            ),

            require_evidence=(
                self.settings.ai_require_evidence
            ),

            require_human_review=(
                self.settings.ai_require_human_review
            ),

            track_usage=self.settings.ai_track_usage,

            track_costs=self.settings.ai_track_costs,
        )

    def build_all(
        self,
    ) -> Mapping[
        AIConfigurationCode,
        AIRuntimeConfiguration,
    ]:
        configurations = (
            self.orchestrator(),
            self.orchestrator_review(),
            self.orchestrator_final_review(),
            self.homologation(),
            self.tic_validation(),
            self.document_extraction(),
            self.embeddings(),
        )
        catalog = {item.code: item for item in configurations}
        if len(catalog) != len(configurations) or set(catalog) != set(AIConfigurationCode):
            raise AIConfigurationError("El catálogo de roles está incompleto o duplicado.")
        return MappingProxyType(catalog)

    @staticmethod
    def to_database_record(
        configuration: AIRuntimeConfiguration,
    ) -> AIConfigurationRecord:
        return AIConfigurationRecord(
            code=configuration.code.value,

            version=configuration.version,

            provider=configuration.provider.value,

            mode=configuration.mode.value,

            model=configuration.model,

            model_version=configuration.model_version,

            parameters=(
                configuration.database_parameters()
            ),

            timeout_ms=configuration.timeout_ms,

            max_retries=configuration.max_retries,

            published_at=None,
        )


@lru_cache
def get_ai_default_factory() -> AIDefaultConfigurationFactory:
    return AIDefaultConfigurationFactory(
        settings=get_settings(),
        registry=get_ai_provider_registry(),
    )


@lru_cache
def get_default_ai_configurations() -> Mapping[
    AIConfigurationCode,
    AIRuntimeConfiguration,
]:
    return get_ai_default_factory().build_all()


def get_default_ai_configuration(
    code: AIConfigurationCode,
) -> AIRuntimeConfiguration:
    configurations = get_default_ai_configurations()

    configuration = configurations.get(code)

    if configuration is None:
        raise AIConfigurationNotFoundError(
            f"No existe una configuración para {code.value}."
        )

    return configuration
