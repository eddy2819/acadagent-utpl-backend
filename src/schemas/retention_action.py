from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
)

from src.schemas.common import NonBlankText


class RetentionActionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    policy_id: UUID
    batch_id: UUID
    storage: str
    scheduled_at: datetime
    status: str
    hold_reason: str | None
    review_at: datetime | None
    executed_at: datetime | None
    affected_count: int | None


class RetentionActionRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    policy_id: UUID
    batch_id: UUID
    storage: NonBlankText
    scheduled_at: AwareDatetime
    status: Literal["scheduled", "held", "executed", "failed"]
    hold_reason: NonBlankText | None = None
    review_at: AwareDatetime | None = None
    executed_at: AwareDatetime | None = None
    affected_count: Annotated[int, Field(strict=True, ge=0, le=2147483647)] | None = (
        None
    )
