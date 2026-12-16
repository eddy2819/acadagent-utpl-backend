from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from src.schemas.common import NonBlankText, PositiveInteger


class RetentionPolicyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    category: str
    version: int
    purpose: str
    start_event: str
    retention_days: int | None
    action: str
    approved_at: datetime


class RetentionPolicyRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    category: NonBlankText
    version: PositiveInteger
    purpose: NonBlankText
    start_event: NonBlankText
    retention_days: Annotated[int, Field(strict=True, ge=0, le=2147483647)] | None = (
        None
    )
    action: NonBlankText
    approved_at: AwareDatetime
