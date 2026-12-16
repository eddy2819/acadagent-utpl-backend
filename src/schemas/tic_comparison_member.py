from uuid import UUID

from pydantic import BaseModel, ConfigDict, StrictBool

from src.schemas.common import PositiveInteger


class TicComparisonMemberRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    execution_id: UUID
    evaluation_id: UUID
    position: int
    recommended: bool


class TicComparisonMemberRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    execution_id: UUID
    evaluation_id: UUID
    position: PositiveInteger
    recommended: StrictBool
