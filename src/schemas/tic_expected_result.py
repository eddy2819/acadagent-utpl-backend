from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import NonBlankText, PositiveInteger


class TicExpectedResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    version_id: UUID
    objective_id: UUID
    position: int
    description: str


class TicExpectedResultCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    objective_position: PositiveInteger
    description: NonBlankText
