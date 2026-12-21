from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class AcademicOption(BaseModel):
    id: UUID
    name: str


class AcademicSelection(BaseModel):
    options: list[AcademicOption] = Field(default_factory=list)
    selected_id: UUID | None = None
    auto_selected: bool = False


class AcademicContextRead(BaseModel):
    source: Literal["local"] = "local"
    timezone: str = "America/Guayaquil"
    program: AcademicSelection
    modality: AcademicSelection
    study_plan: AcademicSelection
    call: AcademicSelection
    curriculum: dict | None = None
    survey: dict
    rubric_version_id: UUID | None = None
    rule_version_id: UUID | None = None
    required_proposals: int | None = None
    requires_selection: list[str]
    invalidated_fields: list[str]
    requires_confirmation: bool = True
    verification_status: Literal["unverified"] = "unverified"
    can_save_draft: bool
    can_upload: bool
    can_submit: bool = False
    blocking_reasons: list[str]
