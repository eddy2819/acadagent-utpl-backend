from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.enums import CaseFileStatus

SupportedProcessType = Literal[
    "course_equivalency",
    "proposal_validation",
]


class CaseFileCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_study_plan_id: UUID
    process_type: SupportedProcessType


class CaseFileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    applicant_id: UUID
    target_study_plan_id: UUID
    process_type: str
    current_status: CaseFileStatus
    created_at: datetime
    updated_at: datetime
