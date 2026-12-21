"""Public contracts for system administrators. No credentials or runtime inputs."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.enums import AIConfigurationCode, AIProvider
from src.schemas.ai_runtime import EmbeddingParameters, GenerationParameters


class ConfigurationVersion(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    provider: AIProvider
    model: str = Field(min_length=1, max_length=150)
    model_version: str = Field(
        min_length=1, max_length=150, pattern=r"^[a-zA-Z0-9._:/-]+$"
    )
    parameters: GenerationParameters | EmbeddingParameters
    timeout_ms: int = Field(ge=1000, le=600000, strict=True)
    max_retries: int = Field(ge=0, le=10, strict=True)


class ConfigurationCreate(ConfigurationVersion):
    code: AIConfigurationCode


class AIStatus(BaseModel):
    enabled: bool
    cloud_enabled: bool
    local_enabled: bool
    rag_enabled: bool
    workflow_version: str
    configurations: dict[str, str]
    policies: dict[str, str]
    templates: dict[str, str]
    profiles: dict[str, str]
    issues: list[str]


class AIAuditRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    actor_id: UUID | None
    action: str
    entity_type: str
    entity_id: UUID | None
    request_id: str | None
    occurred_at: datetime
