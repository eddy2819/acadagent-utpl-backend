from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.common import NonBlankText, PositiveInteger


class RubricCriterionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    rubric_version_id: UUID
    code: str
    name: str
    description: str
    weight: Decimal
    position: int
    min_value: Decimal
    max_value: Decimal


class RubricCriterionRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    rubric_version_id: UUID
    code: NonBlankText
    name: NonBlankText
    description: NonBlankText
    weight: Annotated[Decimal, Field(allow_inf_nan=False)]
    position: PositiveInteger
    min_value: Annotated[Decimal, Field(allow_inf_nan=False)]
    max_value: Annotated[Decimal, Field(allow_inf_nan=False)]
