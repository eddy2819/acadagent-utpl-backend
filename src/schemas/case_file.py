from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

from src.enums import CaseFileStatus

ProcessType = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=100,
        pattern=r"^[a-z][a-z0-9_]*$",
    ),
]


class CaseFileCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_study_plan_id: UUID
    process_type: ProcessType


class CaseFileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    applicant_id: UUID
    target_study_plan_id: UUID
    process_type: str
    current_status: CaseFileStatus
    created_at: datetime
    updated_at: datetime
