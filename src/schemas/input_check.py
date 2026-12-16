from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.common import NonBlankText


class InputCheckRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    routing_decision_id: UUID
    control: str
    result: str
    quantity: int | None
    checked_at: datetime


class InputCheckRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    routing_decision_id: UUID
    control: NonBlankText
    result: NonBlankText
    quantity: Annotated[int, Field(strict=True, ge=0, le=2147483647)] | None = None
