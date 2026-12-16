from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import NonBlankText


class OutputValidationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    model_call_id: UUID
    control: str
    version: str
    result: str
    error_code: str | None
    validated_at: datetime


class OutputValidationRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    model_call_id: UUID
    control: NonBlankText
    version: NonBlankText
    result: NonBlankText
    error_code: NonBlankText | None = None
