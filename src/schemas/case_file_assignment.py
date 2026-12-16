from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class CaseFileAssignmentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assigned_user_id: UUID
    role_id: UUID


class CaseFileAssignmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_file_id: UUID
    assigned_user_id: UUID
    role_id: UUID
    assigned_by: UUID
    assigned_at: datetime
    ended_at: datetime | None
