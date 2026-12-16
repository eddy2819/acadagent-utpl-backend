from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class SubmissionDocumentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_version_id: UUID


class SubmissionDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    submission_id: UUID
    document_version_id: UUID
    created_at: datetime
