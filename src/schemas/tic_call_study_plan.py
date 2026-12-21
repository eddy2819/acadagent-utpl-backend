from uuid import UUID

from pydantic import Field, StrictBool

from src.schemas.academic_base import InputModel, TimestampRead


class PlanConfiguration(InputModel):
    survey_version_id: UUID | None = None
    rubric_version_id: UUID | None = None
    extended_rubric_version_id: UUID | None = None
    rule_version_id: UUID | None = None
    required_proposals: int = Field(default=2, ge=1, le=2, strict=True)
    profile_required: StrictBool = False


class TicCallStudyPlanCreate(PlanConfiguration):
    study_plan_id: UUID


class TicCallStudyPlanUpdate(InputModel):
    is_active: StrictBool


class TicCallStudyPlanRead(TimestampRead):
    tic_call_id: UUID
    study_plan_id: UUID
    is_active: bool
    survey_version_id: UUID | None
    rubric_version_id: UUID | None
    extended_rubric_version_id: UUID | None
    rule_version_id: UUID | None
    required_proposals: int
    profile_required: bool
