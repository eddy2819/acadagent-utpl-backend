"""Agent profile versioning and execution binding."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.ai.configuration.agent_mapping import (
    expected_configuration_code,
)
from src.ai.exceptions import (
    AIConfigurationError,
    AIConfigurationNotFoundError,
)
from src.enums import (
    AIAgent,
    AINode,
    AIProcessType,
)
from src.models.agent_profile import AgentProfile
from src.models.execution import Execution
from src.models.execution_profile import ExecutionProfile
from src.schemas.agent_profile import (
    AgentProfileRead,
    AgentProfileRecord,
)
from src.schemas.ai_profile import AIAgentProfileCreate
from src.services.ai.audit import record_change
from src.services.ai.common import lock_resource
from src.services.ai.configuration_service import (
    AIConfigurationService,
)
from src.services.ai.template_service import (
    AITemplateService,
)


class AIProfileService:
    def __init__(self, db: Session):
        self.db = db

        self.configurations = AIConfigurationService(db)

        self.templates = AITemplateService(db)

    def get(
        self,
        profile_id: UUID,
    ) -> AgentProfile:
        profile = self.db.get(
            AgentProfile,
            profile_id,
        )

        if profile is None:
            raise AIConfigurationNotFoundError(
                "Perfil de agente inexistente."
            )

        return profile

    def current(
        self,
        agent: AIAgent,
        node: AINode,
        workflow_version: str,
    ) -> AgentProfile:
        expected_configuration_code(
            agent,
            node,
        )

        statement = (
            select(AgentProfile)
            .where(
                AgentProfile.agent == agent.value,
                AgentProfile.node == node.value,
                AgentProfile.workflow_version
                == workflow_version,
            )
            .order_by(
                AgentProfile.version.desc()
            )
            .limit(1)
        )

        profile = self.db.scalar(statement)

        if profile is None:
            raise AIConfigurationNotFoundError(
                f"No existe perfil para "
                f"{agent.value}/{node.value}."
            )

        return profile

    def create_version(
        self,
        data: AIAgentProfileCreate,
        *,
        actor_id: UUID | None = None,
    ) -> AgentProfile:
        expected_code = expected_configuration_code(
            data.agent,
            data.node,
        )

        configuration = self.configurations.resolve_published(
            data.configuration_id,
            require_enabled=False,
        )

        if configuration.code != expected_code:
            raise AIConfigurationError(
                "La configuración no corresponde "
                "al agente y nodo seleccionados."
            )

        if configuration.generation is None:
            raise AIConfigurationError(
                "El perfil requiere un modelo generativo."
            )

        if (
            data.token_limit
            > configuration.generation.max_output_tokens
        ):
            raise AIConfigurationError(
                "El límite de tokens del perfil supera "
                "el máximo de la configuración."
            )

        self.templates.resolve(
            data.template_id
        )

        resource = (
            f"agent_profiles:{data.agent.value}:"
            f"{data.node.value}:{data.workflow_version}"
        )

        lock_resource(
            self.db,
            resource,
        )

        statement = select(
            func.max(AgentProfile.version)
        ).where(
            AgentProfile.agent == data.agent.value,
            AgentProfile.node == data.node.value,
            AgentProfile.workflow_version
            == data.workflow_version,
        )

        current_version = self.db.scalar(statement)

        record = AgentProfileRecord(
            agent=data.agent.value,
            node=data.node.value,
            workflow_version=data.workflow_version,
            version=(current_version or 0) + 1,
            token_limit=data.token_limit,
            configuration_id=data.configuration_id,
            template_id=data.template_id,
        )

        profile = AgentProfile(
            **record.model_dump()
        )

        self.db.add(profile)
        self.db.flush()

        record_change(self.db, actor_id, profile, "profile.created")
        return profile

    def history(
        self,
        agent: AIAgent,
        node: AINode,
        workflow_version: str,
        *,
        offset: int = 0,
        limit: int = 20,
    ) -> list[AgentProfileRead]:
        statement = (
            select(AgentProfile)
            .where(
                AgentProfile.agent == agent.value,
                AgentProfile.node == node.value,
                AgentProfile.workflow_version
                == workflow_version,
            )
            .order_by(
                AgentProfile.version.desc()
            )
            .offset(offset)
            .limit(limit)
        )

        return [
            AgentProfileRead.model_validate(row)
            for row in self.db.scalars(statement)
        ]

    def get_execution(
        self,
        execution_id: UUID,
    ) -> Execution:
        execution = self.db.get(
            Execution,
            execution_id,
        )

        if execution is None:
            raise AIConfigurationNotFoundError(
                "Ejecución inexistente."
            )

        return execution

    @staticmethod
    def validate_process(
        execution: Execution,
        agent: AIAgent,
    ) -> None:
        process = AIProcessType(
            execution.process_type
        )

        if agent == AIAgent.ORCHESTRATOR:
            return

        if agent.value != process.value:
            raise AIConfigurationError(
                "El agente no corresponde "
                "al proceso de la ejecución."
            )

    def bind_execution(
        self,
        execution_id: UUID,
        agent: AIAgent,
        node: AINode,
        *,
        priority: int = 1,
    ) -> AgentProfile:
        if priority < 1:
            raise AIConfigurationError(
                "La prioridad debe ser positiva."
            )

        execution = self.get_execution(
            execution_id
        )

        if execution.status not in {
            "pending",
            "running",
            "waiting",
        }:
            raise AIConfigurationError(
                "La ejecución ya está cerrada."
            )

        self.validate_process(
            execution,
            agent,
        )

        expected_configuration_code(
            agent,
            node,
        )

        resource = (
            f"execution_profiles:{execution_id}:"
            f"{node.value}:{priority}"
        )

        lock_resource(
            self.db,
            resource,
        )

        existing = self.db.scalar(
            select(ExecutionProfile).where(
                ExecutionProfile.execution_id
                == execution_id,

                ExecutionProfile.node == node.value,

                ExecutionProfile.priority == priority,
            )
        )

        if existing is not None:
            profile = self.get(
                existing.agent_profile_id
            )

            if (
                profile.agent != agent.value
                or profile.workflow_version
                != execution.workflow_version
            ):
                raise AIConfigurationError(
                    "El perfil registrado es incompatible "
                    "con la ejecución."
                )

            return profile

        profile = self.current(
            agent=agent,
            node=node,
            workflow_version=execution.workflow_version,
        )

        binding = ExecutionProfile(
            execution_id=execution.id,
            agent_profile_id=profile.id,
            node=node.value,
            priority=priority,
        )

        self.db.add(binding)
        self.db.flush()

        return profile
