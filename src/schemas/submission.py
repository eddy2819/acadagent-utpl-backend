from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.enums import SubmissionStatus


class SubmissionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_file_id: UUID


class SubmissionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_file_id: UUID
    submission_number: int
    review_status: SubmissionStatus
    submitted_at: datetime | None
    created_at: datetime
    updated_at: datetime
