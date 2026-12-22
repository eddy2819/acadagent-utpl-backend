"""Central entry point for AI runtime configuration."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from src.ai.configuration.resolver import (
        AIConfigurationResolver,
        AIPrivacyFilter,
    )
from collections.abc import Mapping
from functools import lru_cache

from src.ai.configuration.agent_mapping import node_configuration_code
from src.ai.configuration.defaults import (
    AIDefaultConfigurationFactory,
    get_ai_default_factory,
    get_default_ai_configurations,
)
from src.ai.configuration.registry import (
    AIProviderRegistry,
    get_ai_provider_registry,
)
from src.ai.configuration.validators import (
    AIConfigurationValidator,
)
from src.ai.exceptions import (
    AIConfigurationNotFoundError,
)
from src.enums import (
    AIAgent,
    AIConfigurationCode,
    AINode,
)
from src.schemas.ai_provider import (
    AIProviderListRead,
)
from src.schemas.ai_runtime import (
    AIGovernanceConfiguration,
    AIRuntimeConfiguration,
    RAGRuntimeConfiguration,
)


class AIRuntime:
    def __init__(
        self,
        registry: AIProviderRegistry,
        factory: AIDefaultConfigurationFactory,
        configurations: Mapping[
            AIConfigurationCode,
            AIRuntimeConfiguration,
        ],
    ):
        self._registry = registry

        self._factory = factory

        self._configurations = configurations

        self._validator = AIConfigurationValidator(
            registry
        )

    def configuration(
        self,
        code: AIConfigurationCode,
    ) -> AIRuntimeConfiguration:
        configuration = self._configurations.get(
            code
        )

        if configuration is None:
            raise AIConfigurationNotFoundError(
                f"Configuración inexistente: {code.value}."
            )

        return configuration

    def default_for_node(
        self, agent: AIAgent, node: AINode
    ) -> AIRuntimeConfiguration | None:
        """Inspect defaults without enabling providers or bypassing execution profiles."""
        code = node_configuration_code(agent, node)
        return self.configuration(code) if code is not None else None

    def require_configured_provider(
        self,
        code: AIConfigurationCode,
    ) -> AIRuntimeConfiguration:
        configuration = self.configuration(code)

        return self._validator.validate(
            configuration,
            require_enabled=True,
        )

    def providers(self) -> AIProviderListRead:
        return self._registry.list_providers()

    def configurations(
        self,
    ) -> tuple[AIRuntimeConfiguration, ...]:
        return tuple(
            self._configurations.values()
        )

    def rag(self) -> RAGRuntimeConfiguration:
        return self._factory.rag()

    def governance(self) -> AIGovernanceConfiguration:
        return self._factory.governance()

    def resolver(
        self,
        db: "Session",
        *,
        privacy_filter: "AIPrivacyFilter | None" = None,
    ) -> "AIConfigurationResolver":
        from src.ai.configuration.resolver import (
            AIConfigurationResolver,
        )

        return AIConfigurationResolver(
            db,
            privacy_filter=privacy_filter,
        )

    def default_configuration(
        self,
        code: AIConfigurationCode,
    ) -> AIRuntimeConfiguration:
        return self.configuration(code)

    def published_configuration(
        self,
        db: "Session",
        code: AIConfigurationCode,
        *,
        require_enabled: bool = True,
    ) -> AIRuntimeConfiguration:
        return self.resolver(db).resolve_configuration(
            code,
            require_enabled=require_enabled,
        )


@lru_cache
def get_ai_runtime() -> AIRuntime:
    return AIRuntime(
        registry=get_ai_provider_registry(),

        factory=get_ai_default_factory(),

        configurations=get_default_ai_configurations(),
    )
