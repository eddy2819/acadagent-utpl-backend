from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import NonBlankText


class HumanReviewRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    report_id: UUID
    assignment_id: UUID
    previous_review_id: UUID | None
    stage: str
    result: str
    observations: str | None
    reviewed_at: datetime
    evaluation_id: UUID | None
    execution_id: UUID


class HumanReviewRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    report_id: UUID
    assignment_id: UUID
    previous_review_id: UUID | None = None
    stage: NonBlankText
    result: NonBlankText
    observations: NonBlankText | None = None
    evaluation_id: UUID | None = None
    execution_id: UUID
