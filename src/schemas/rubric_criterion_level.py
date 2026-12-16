from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.common import NonBlankText


class RubricCriterionLevelRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    criterion_id: UUID
    label: str
    value: Decimal
    descriptor: str


class RubricCriterionLevelRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    criterion_id: UUID
    label: NonBlankText
    value: Annotated[Decimal, Field(allow_inf_nan=False)]
    descriptor: NonBlankText
