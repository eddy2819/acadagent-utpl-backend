"""Validation rules for AI runtime configurations."""

from src.ai.configuration.registry import (
    AIProviderRegistry,
)
from src.ai.exceptions import (
    AIConfigurationError,
)
from src.enums import (
    AICapability,
    AIConfigurationCode,
    AIExecutionMode,
    AIModelType,
)
from src.schemas.ai_runtime import (
    AIRuntimeConfiguration,
)

STRUCTURED_GENERATION = frozenset(
    {AICapability.TEXT_GENERATION, AICapability.STRUCTURED_OUTPUT}
)

REQUIRED_ROLE_CAPABILITIES: dict[
    AIConfigurationCode,
    frozenset[AICapability],
] = {
    AIConfigurationCode.ORCHESTRATOR: frozenset(
        {
            AICapability.TEXT_GENERATION,
            AICapability.STRUCTURED_OUTPUT,
            AICapability.TOOL_CALLING,
        }
    ),

    AIConfigurationCode.ORCHESTRATOR_REVIEW: STRUCTURED_GENERATION,
    AIConfigurationCode.ORCHESTRATOR_FINAL_REVIEW: STRUCTURED_GENERATION,
    AIConfigurationCode.HOMOLOGATION: STRUCTURED_GENERATION,
    AIConfigurationCode.TIC_VALIDATION: STRUCTURED_GENERATION,
    AIConfigurationCode.DOCUMENT_EXTRACTION: frozenset(
        {
            AICapability.TEXT_GENERATION,
            AICapability.STRUCTURED_OUTPUT,
            AICapability.DOCUMENT_EXTRACTION,
        }
    ),

    AIConfigurationCode.EMBEDDINGS: frozenset(
        {
            AICapability.EMBEDDINGS,
        }
    ),
}


LOCAL_ONLY_ROLES = frozenset(
    {
        AIConfigurationCode.DOCUMENT_EXTRACTION,
        AIConfigurationCode.EMBEDDINGS,
    }
)


class AIConfigurationValidator:
    def __init__(
        self,
        registry: AIProviderRegistry,
    ):
        self.registry = registry

    def validate(
        self,
        configuration: AIRuntimeConfiguration,
        *,
        require_enabled: bool = False,
    ) -> AIRuntimeConfiguration:
        provider = self.registry.get_provider(
            configuration.provider
        )

        model = self.registry.get_model(
            configuration.provider,
            configuration.model,
        )

        if provider.mode != configuration.mode:
            raise AIConfigurationError(
                "El modo de ejecución no corresponde "
                "al proveedor configurado."
            )

        if model.model_type != configuration.model_type:
            raise AIConfigurationError(
                "El tipo de modelo no corresponde "
                "a la configuración."
            )

        self._validate_role(configuration)

        self._validate_capabilities(configuration)

        self._validate_execution_mode(configuration)

        if require_enabled:
            self.registry.require_enabled(
                configuration.provider
            )

        return configuration

    @staticmethod
    def _validate_role(
        configuration: AIRuntimeConfiguration,
    ) -> None:
        if configuration.code == AIConfigurationCode.EMBEDDINGS:
            expected_type = AIModelType.EMBEDDING
        else:
            expected_type = AIModelType.GENERATIVE

        if configuration.model_type != expected_type:
            raise AIConfigurationError(
                f"El rol {configuration.code.value} "
                f"requiere un modelo {expected_type.value}."
            )

    def _validate_capabilities(
        self,
        configuration: AIRuntimeConfiguration,
    ) -> None:
        required = REQUIRED_ROLE_CAPABILITIES[
            configuration.code
        ]

        if not required.issubset(
            configuration.required_capabilities
        ):
            raise AIConfigurationError(
                f"Faltan capacidades obligatorias para "
                f"{configuration.code.value}."
            )

        for capability in configuration.required_capabilities:
            self.registry.require_capability(
                provider=configuration.provider,
                model_name=configuration.model,
                capability=capability,
            )

        if (
            AICapability.STRUCTURED_OUTPUT in required
            and configuration.generation is not None
            and not configuration.generation.structured_output
        ):
            raise AIConfigurationError(
                "Este rol requiere respuestas estructuradas."
            )

    @staticmethod
    def _validate_execution_mode(configuration: AIRuntimeConfiguration) -> None:
        # Only document extraction and embeddings have local implementations.
        expected = (
            AIExecutionMode.LOCAL
            if configuration.code in LOCAL_ONLY_ROLES
            else AIExecutionMode.CLOUD
        )
        if configuration.mode != expected:
            raise AIConfigurationError(
                f"El rol {configuration.code.value} requiere el modo {expected.value}."
            )
