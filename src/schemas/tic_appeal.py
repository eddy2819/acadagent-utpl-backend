from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import NonBlankText


class TicAppealRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    resolution_id: UUID
    submitted_at: datetime
    status: str
    reason: str
    response_review_id: UUID | None
    response_resolution_id: UUID | None


class TicAppealRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    resolution_id: UUID
    status: NonBlankText
    reason: NonBlankText
    response_review_id: UUID | None = None
    response_resolution_id: UUID | None = None
