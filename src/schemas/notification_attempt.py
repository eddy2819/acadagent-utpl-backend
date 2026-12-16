from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import NonBlankText, PositiveInteger


class NotificationAttemptRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    notification_id: UUID
    attempt_number: int
    result: str
    provider_reference: str | None
    error_code: str | None
    occurred_at: datetime


class NotificationAttemptRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    notification_id: UUID
    attempt_number: PositiveInteger
    result: NonBlankText
    provider_reference: NonBlankText | None = None
    error_code: NonBlankText | None = None
