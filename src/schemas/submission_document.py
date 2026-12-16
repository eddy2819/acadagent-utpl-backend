from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.document_version import DocumentVersionRead


class SubmissionDocumentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_version_id: UUID


class SubmissionDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    submission_id: UUID
    document_version_id: UUID
    created_at: datetime


class SubmissionAttachmentRead(BaseModel):
    submission_id: UUID
    created_at: datetime
    title: str
    document_type: str
    version: DocumentVersionRead
