from datetime import datetime
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
)

from src.enums import ProcessingAttemptStatus
from src.schemas.common import LongText, PositiveInteger

NonBlankText = LongText


class DocumentProcessingCreateInternal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_version_id: UUID
    stage: NonBlankText
    attempt_number: PositiveInteger
    tool_name: NonBlankText
    tool_version: NonBlankText


class DocumentProcessingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_version_id: UUID
    stage: str
    attempt_number: int
    tool_name: str
    tool_version: str
    status: ProcessingAttemptStatus
    started_at: datetime | None
    finished_at: datetime | None
    error_code: str | None
