from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.schemas.common import NonBlankText


class TicScoreRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    evaluation_id: UUID
    criterion_id: UUID
    rubric_version_id: UUID
    level_id: UUID | None
    status: str
    contribution: Decimal | None
    rationale: str


class TicScoreRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    evaluation_id: UUID
    criterion_id: UUID
    rubric_version_id: UUID
    level_id: UUID | None = None
    status: Literal["pending", "scored"]
    contribution: Annotated[Decimal, Field(allow_inf_nan=False)] | None = None
    rationale: NonBlankText

    @model_validator(mode="after")
    def check_score(self):
        if self.status == "pending" and (
            self.contribution is not None or self.level_id is not None
        ):
            raise ValueError("Un criterio pendiente no tiene nivel ni aporte.")
        if self.status == "scored" and (
            self.contribution is None or self.level_id is None
        ):
            raise ValueError("Falta el nivel o el aporte del criterio.")
        return self
