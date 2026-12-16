from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, JsonValue

from src.schemas.common import NonBlankText, PositiveInteger


class RubricVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    code: str
    version: int
    process_type: str
    stage: str
    weight_unit: str
    expected_weight: Decimal
    calculation_method: str
    rounding_rules: dict[str, JsonValue] | None
    published_at: datetime | None


class RubricVersionRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    code: NonBlankText
    version: PositiveInteger
    process_type: Literal["proposal_validation", "course_equivalency"]
    stage: NonBlankText
    weight_unit: NonBlankText
    expected_weight: Annotated[Decimal, Field(allow_inf_nan=False)]
    calculation_method: NonBlankText
    rounding_rules: dict[str, JsonValue] | None = None
    published_at: AwareDatetime | None = None
