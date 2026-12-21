"""Agent profile management schemas."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.enums import (
    AIAgent,
    AINode,
)


class AIAgentProfileCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    agent: AIAgent

    node: AINode

    workflow_version: str = Field(
        min_length=1,
        max_length=50,
    )

    token_limit: int = Field(
        ge=1,
        le=131072,
    )

    configuration_id: UUID

    template_id: UUID
