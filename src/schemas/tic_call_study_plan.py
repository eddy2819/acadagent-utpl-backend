from uuid import UUID

from pydantic import StrictBool

from src.schemas.academic_base import InputModel, TimestampRead


class TicCallStudyPlanCreate(InputModel):
    study_plan_id: UUID


class TicCallStudyPlanUpdate(InputModel):
    is_active: StrictBool


class TicCallStudyPlanRead(TimestampRead):
    tic_call_id: UUID
    study_plan_id: UUID
    is_active: bool
