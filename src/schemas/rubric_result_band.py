from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictBool

from src.schemas.common import NonBlankText


class RubricResultBandRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    rubric_version_id: UUID
    lower_bound: Decimal
    upper_bound: Decimal
    include_lower: bool
    include_upper: bool
    result: str


class RubricResultBandRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    rubric_version_id: UUID
    lower_bound: Annotated[Decimal, Field(allow_inf_nan=False)]
    upper_bound: Annotated[Decimal, Field(allow_inf_nan=False)]
    include_lower: StrictBool
    include_upper: StrictBool
    result: NonBlankText
