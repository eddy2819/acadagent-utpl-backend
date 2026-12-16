from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
)

from src.schemas.common import NonBlankText


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    case_file_id: UUID
    submission_id: UUID | None
    review_id: UUID | None
    recipient_email: str
    event_type: str
    idempotency_key: str
    status: str
    scheduled_at: datetime
    sent_at: datetime | None
    resolution_id: UUID | None


class NotificationRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    case_file_id: UUID
    submission_id: UUID | None = None
    review_id: UUID | None = None
    recipient_email: NonBlankText
    event_type: NonBlankText
    idempotency_key: NonBlankText
    status: Literal["pending", "sending", "sent", "failed", "cancelled"]
    scheduled_at: AwareDatetime
    sent_at: AwareDatetime | None = None
    resolution_id: UUID | None = None
