from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import NonBlankText


class AuditEventCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor_id: UUID | None = None
    action: NonBlankText
    entity_type: NonBlankText
    entity_id: UUID | None = None
    request_id: NonBlankText | None = None
    details: dict | None = None


class AuditEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_id: UUID | None
    action: str
    entity_type: str
    entity_id: UUID | None
    request_id: str | None
    details: dict | None
    occurred_at: datetime
