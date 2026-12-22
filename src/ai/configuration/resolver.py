"""Central AI configuration resolution for academic workflows."""

from typing import Protocol
from uuid import UUID

from sqlalchemy.orm import Session

from src.ai.configuration.agent_mapping import (
    expected_configuration_code,
    node_configuration_code,
    review_node_enabled,
)
from src.ai.exceptions import (
    AIConfigurationError,
    AIPolicyViolationError,
)
from src.config import get_settings
from src.enums import (
    AIAgent,
    AIAllowedField,
    AIConfigurationCode,
    AIExecutionMode,
    AINode,
    AIProcessType,
    AIProvider,
)
from src.models.execution import Execution
from src.models.execution_embedding_config import ExecutionEmbeddingConfig
from src.schemas.ai_generation import GenerationRequest
from src.schemas.ai_privacy import AISanitizedPayload
from src.schemas.ai_resolution import AIResolvedExecution
from src.schemas.ai_runtime import AIRuntimeConfiguration
from src.services.ai.configuration_service import (
    AIConfigurationService,
)
from src.services.ai.policy_service import (
    AIPolicyService,
)
from src.services.ai.profile_service import (
    AIProfileService,
)
from src.services.ai.template_service import (
    AITemplateService,
)


class AIPrivacyFilter(Protocol):
    """Trusted anonymization implementation."""

    def sanitize(
        self,
        *,
        process_type: AIProcessType,
        fields: dict,
        filter_version: str,
        policy_id: UUID | None = None,
    ) -> AISanitizedPayload:
        ...


class AIConfigurationResolver:
    def __init__(
        self,
        db: Session,
        *,
        privacy_filter: AIPrivacyFilter | None = None,
    ):
        self.db = db

        self.configurations = AIConfigurationService(db)

        self.profiles = AIProfileService(db)

        self.policies = AIPolicyService(db)

        self.templates = AITemplateService(db)

        self.privacy_filter = privacy_filter

    def resolve_configuration(
        self,
        code: AIConfigurationCode,
        *,
        require_enabled: bool = True,
    ) -> AIRuntimeConfiguration:
        configuration = self.configurations.current(
            code
        )

        return self.configurations.resolve_published(
            configuration.id,
            require_enabled=require_enabled,
        )

    @staticmethod
    def _require_active_node(node: AINode) -> None:
        if not review_node_enabled(node, get_settings().supervision()):
            raise AIConfigurationError(f"La revisión {node.value} está deshabilitada.")

    def published_for_node(
        self, agent: AIAgent, node: AINode, *, require_enabled: bool = True
    ) -> AIRuntimeConfiguration | None:
        """Inspect the current publication. Executions still use their pinned profile."""
        code = node_configuration_code(agent, node)
        if code is None:
            return None
        if require_enabled:
            self._require_active_node(node)
        return self.resolve_configuration(code, require_enabled=require_enabled)

    def resolve_embeddings(
        self, *, execution_id: UUID | None = None
    ) -> AIRuntimeConfiguration:
        if execution_id is None:
            configuration = self.published_for_node(
                AIAgent.ORCHESTRATOR, AINode.GENERATE_EMBEDDINGS
            )
        else:
            execution = self.db.get(
                Execution, execution_id, with_for_update=True, populate_existing=True
            )
            if execution is None or execution.status not in {"pending", "running"}:
                raise AIConfigurationError("La ejecución no admite vectorización.")
            binding = self.db.get(ExecutionEmbeddingConfig, execution_id)
            if binding is None:
                current = self.configurations.current(AIConfigurationCode.EMBEDDINGS)
                binding = ExecutionEmbeddingConfig(
                    execution_id=execution_id, configuration_id=current.id
                )
                self.db.add(binding)
            configuration = self.configurations.resolve_published(
                binding.configuration_id
            )
            if configuration.code != AIConfigurationCode.EMBEDDINGS:
                raise AIConfigurationError(
                    "Configuración de vectorización incompatible."
                )
            self.db.flush()

        if configuration is None or configuration.mode != AIExecutionMode.LOCAL:
            raise AIConfigurationError("Los embeddings deben procesarse localmente.")

        if configuration.embedding is None:
            raise AIConfigurationError("Configuración de embeddings incompleta.")

        return configuration

    def resolve_execution(
        self,
        *,
        execution_id: UUID,
        agent: AIAgent,
        node: AINode,
        requested_fields: frozenset[AIAllowedField],
        priority: int = 1,
    ) -> AIResolvedExecution:
        self._require_active_node(node)
        execution = self.profiles.get_execution(
            execution_id
        )

        process_type = AIProcessType(
            execution.process_type
        )

        profile = self.profiles.bind_execution(
            execution_id=execution_id,
            agent=agent,
            node=node,
            priority=priority,
        )

        configuration = self.configurations.resolve_published(
            profile.configuration_id,
            require_enabled=True,
        )

        expected_code = expected_configuration_code(
            agent,
            node,
        )

        if configuration.code != expected_code:
            raise AIConfigurationError(
                "El perfil tiene una configuración incompatible."
            )

        if configuration.provider == AIProvider.OLLAMA and (
            expected_code != AIConfigurationCode.DOCUMENT_EXTRACTION
            or configuration.mode != AIExecutionMode.LOCAL
        ):
            raise AIConfigurationError(
                "El perfil de Ollama debe corresponder a extracción documental local."
            )

        if configuration.generation is None:
            raise AIConfigurationError(
                "La ejecución requiere un modelo generativo."
            )

        template = self.templates.resolve(
            profile.template_id
        )

        authorization = self.policies.authorize_fields(
            process_type=process_type,
            destination=configuration.mode,
            fields=requested_fields,
        )

        if (
            configuration.mode == AIExecutionMode.CLOUD
            and self.privacy_filter is None
        ):
            raise AIPolicyViolationError(
                "El proveedor cloud requiere un filtro "
                "de anonimización registrado."
            )

        output_token_limit = min(
            profile.token_limit,
            configuration.generation.max_output_tokens,
        )

        return AIResolvedExecution(
            execution_id=execution.id,

            process_type=process_type,

            agent=agent,

            node=node,

            workflow_version=execution.workflow_version,

            agent_profile_id=profile.id,

            agent_profile_version=profile.version,

            configuration_id=profile.configuration_id,

            configuration=configuration,

            template=template,

            authorization=authorization,

            output_token_limit=output_token_limit,

            priority=priority,
        )

    def prepare_messages(
        self,
        resolved: AIResolvedExecution,
        payload: dict,
    ) -> list[dict[str, str]]:
        expected_fields = {
            field.value
            for field in resolved.authorization.authorized_fields
        }

        if set(payload) != expected_fields:
            raise AIPolicyViolationError(
                "Los campos recibidos no corresponden "
                "a la autorización."
            )

        authorization = self.policies.authorize_fields(
            process_type=resolved.process_type,
            destination=resolved.configuration.mode,
            fields=resolved.authorization.authorized_fields,
        )

        if (
            authorization.policy_id
            != resolved.authorization.policy_id
        ):
            raise AIPolicyViolationError(
                "La política cambió. "
                "Debes resolver nuevamente la ejecución."
            )

        if resolved.configuration.mode == AIExecutionMode.CLOUD:
            if self.privacy_filter is None:
                raise AIPolicyViolationError(
                    "No existe un filtro de privacidad disponible."
                )

            sanitized = self.privacy_filter.sanitize(
                process_type=resolved.process_type,
                fields=payload,
                filter_version=authorization.filter_version,
                policy_id=authorization.policy_id,
            )

        else:
            sanitized = AISanitizedPayload(
                filter_version=authorization.filter_version,
                fields=payload,
            )

        authorized_payload = self.policies.validate_payload(
            authorization,
            sanitized,
        )

        return self.templates.build_messages(
            resolved.template,
            authorized_payload,
        )

    def prepare_request(
        self,
        resolved: AIResolvedExecution,
        payload: dict,
    ) -> GenerationRequest:
        messages = self.prepare_messages(resolved, payload)
        return GenerationRequest.from_prepared(resolved, messages)

    def validate_response(
        self,
        resolved: AIResolvedExecution,
        response: dict,
    ) -> None:
        self.templates.validate_output(
            resolved.template,
            response,
        )
