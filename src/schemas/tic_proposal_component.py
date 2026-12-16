from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.common import NonBlankText, PositiveInteger


class TicProposalComponentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    version_id: UUID
    objective_id: UUID
    position: int
    description: str
    estimated_hours: Decimal | None


class TicProposalComponentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    objective_position: PositiveInteger
    description: NonBlankText
    estimated_hours: Decimal | None = Field(default=None, gt=0, allow_inf_nan=False)
