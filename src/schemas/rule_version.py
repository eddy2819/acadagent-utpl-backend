from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, JsonValue

from src.schemas.common import PositiveInteger


class RuleVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    process_type: str
    version: int
    parameters: dict[str, JsonValue]
    approved_at: datetime


class RuleVersionRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    process_type: Literal["proposal_validation", "course_equivalency"]
    version: PositiveInteger
    parameters: dict[str, JsonValue]
    approved_at: AwareDatetime
