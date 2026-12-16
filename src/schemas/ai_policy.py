from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, JsonValue, StrictBool

from src.schemas.common import NonBlankText, PositiveInteger


class AIPolicyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    code: str
    version: int
    process_type: str
    allow_cloud: bool
    allowed_fields: list[JsonValue]
    filter_version: str
    approved_at: datetime
    valid_until: datetime | None


class AIPolicyRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    code: NonBlankText
    version: PositiveInteger
    process_type: Literal["proposal_validation", "course_equivalency"]
    allow_cloud: StrictBool
    allowed_fields: list[JsonValue]
    filter_version: NonBlankText
    approved_at: AwareDatetime
    valid_until: AwareDatetime | None = None
