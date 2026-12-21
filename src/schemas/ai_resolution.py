"""Resolved AI configuration for workflow execution."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.enums import (
    AIAgent,
    AINode,
    AIProcessType,
)
from src.schemas.ai_privacy import (
    AIPrivacyAuthorization,
)
from src.schemas.ai_prompt import (
    AIResolvedTemplate,
)
from src.schemas.ai_runtime import (
    AIRuntimeConfiguration,
)


class AIResolvedExecution(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    execution_id: UUID

    process_type: AIProcessType

    agent: AIAgent

    node: AINode

    workflow_version: str

    agent_profile_id: UUID

    agent_profile_version: int

    configuration_id: UUID

    configuration: AIRuntimeConfiguration

    template: AIResolvedTemplate

    authorization: AIPrivacyAuthorization

    output_token_limit: int

    priority: int
