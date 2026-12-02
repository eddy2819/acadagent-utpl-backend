from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)

from src.enums import ProcessingAttemptStatus

NonBlankText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=200,
    ),
]


class DocumentProcessingCreateInternal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_version_id: UUID
    stage: NonBlankText
    attempt_number: int = Field(
        strict=True,
        ge=1,
        le=2_147_483_647,
    )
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
