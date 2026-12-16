from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import NonBlankText


class TicComparisonRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    execution_id: UUID
    result: str
    rationale: str
    created_at: datetime


class TicComparisonRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    execution_id: UUID
    result: NonBlankText
    rationale: NonBlankText
