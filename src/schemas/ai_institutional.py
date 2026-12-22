"""Administrator-only health summaries without prompts or request bodies."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from src.enums import AIConfigurationCode, AINode, AIProcessType, AIProvider
from src.schemas.ai_admin import AIStatus
from src.schemas.ai_runtime import AIGovernanceConfiguration


class SupervisionRead(BaseModel):
    workflow_version: str
    review_version: str
    policy_hash: str
    governance: AIGovernanceConfiguration
    roles: dict[AINode, AIConfigurationCode]
    controls: list[AINode]
    criteria: dict[AIProcessType, dict[AINode, list[str]]]


class RoleCheck(BaseModel):
    code: AIConfigurationCode
    configuration_id: UUID | None = None
    provider: AIProvider | None = None
    model: str | None = None
    version: int | None = None
    latest_version: int | None = None
    published: bool = False
    verified_at: datetime | None = None
    provider_status: str | None = None
    live: Literal["not_checked", "disabled", "verified", "changed", "error"] = (
        "not_checked"
    )
    issues: list[str] = Field(default_factory=list)


class CatalogDiagnostics(BaseModel):
    checked_at: datetime
    status: AIStatus
    roles: dict[AIConfigurationCode, RoleCheck]
    process_blockers: dict[AIProcessType, list[str]]
    history_issues: list[str]
    versions_checked: int
    live_requested: bool = False
    catalog_consistent: bool = False
    ready_for_execution: bool = False
