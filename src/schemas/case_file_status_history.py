from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.enums import CaseFileStatus
from src.schemas.common import NonBlankText


class CaseFileTransition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    new_status: CaseFileStatus
    reason: NonBlankText | None = None


class CaseFileStatusHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_file_id: UUID
    previous_status: CaseFileStatus | None
    new_status: CaseFileStatus
    changed_by: UUID | None
    reason: str | None
    changed_at: datetime
