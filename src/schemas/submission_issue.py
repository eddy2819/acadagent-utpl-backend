from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StrictBool

from src.schemas.common import NonBlankText, ShortText


class SubmissionIssueCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_version_id: UUID | None = None
    code: ShortText
    detail: NonBlankText
    is_blocking: StrictBool


class SubmissionIssueResolve(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resolution_reason: NonBlankText


class SubmissionIssueRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    submission_id: UUID
    document_version_id: UUID | None
    reported_by: UUID | None
    code: str
    detail: str
    is_blocking: bool
    created_at: datetime
    resolved_at: datetime | None
    resolution_reason: str | None
