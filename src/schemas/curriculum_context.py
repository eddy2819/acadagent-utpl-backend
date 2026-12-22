from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from src.enums import (
    AcademicVerificationStatus,
    CurriculumUsage,
)
from src.schemas.curriculum import (
    CurriculumDetailRead,
)
from src.schemas.curriculum_verification import (
    CurriculumVerificationRead,
)


class StudentCurriculumRecordRead(BaseModel):
    record_id: UUID | None = None

    study_plan_id: UUID

    current_cycle: int | None = None

    admission_period_id: UUID | None = None

    verification_status: (
        AcademicVerificationStatus
        | Literal["unverified"]
    ) = "unverified"

    verified_at: datetime | None = None

    is_primary: bool = False


class CurriculumContextItem(BaseModel):
    usage: CurriculumUsage

    verification: CurriculumVerificationRead

    curriculum: CurriculumDetailRead

    syllabi: dict[str, dict] = Field(
        default_factory=dict
    )

class StudentCurriculumContextRead(BaseModel):
    study_plan_id: UUID

    student_record: StudentCurriculumRecordRead

    primary_curriculum: CurriculumContextItem

    selected_itinerary: int | None = None

    itinerary_source: Literal[
        "student_declared",
        "not_selected",
    ] = "not_selected"

    limitations: list[str] = Field(
        default_factory=list
    )


class AgentCurriculumContextRead(BaseModel):
    schema_version: Literal[1, 2] = 2

    captured_at: datetime

    primary_curriculum: CurriculumContextItem

    reference_curricula: list[
        CurriculumContextItem
    ] = Field(default_factory=list)

    selected_itinerary: int | None = None

    itinerary_source: Literal[
        "student_declared",
        "not_selected",
    ] = "not_selected"

    student_verification_status: (
        AcademicVerificationStatus
        | Literal["unverified"]
    )

    limitations: list[str] = Field(
        default_factory=list
    )


class SubmissionCurriculumContextRead(BaseModel):
    submission_id: UUID

    submitted_at: datetime

    context: AgentCurriculumContextRead
