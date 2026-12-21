from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from src.enums import (
    AcademicVerificationStatus,
    CurriculumVerificationState,
)


class AcademicOption(BaseModel):
    id: UUID
    name: str


class AcademicSelection(BaseModel):
    options: list[AcademicOption] = Field(
        default_factory=list
    )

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

    verification_status: (
        AcademicVerificationStatus
        | Literal["unverified"]
    ) = "unverified"

    curriculum_verification_status: (
        CurriculumVerificationState
    ) = CurriculumVerificationState.UNVERIFIED

    available_itineraries: list[int] = Field(
        default_factory=list
    )

    current_cycle: int | None = None

    academic_record_id: UUID | None = None

    can_save_draft: bool

    can_upload: bool

    can_submit: bool = False

    blocking_reasons: list[str]
