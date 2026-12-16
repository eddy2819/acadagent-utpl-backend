from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, JsonValue

from src.schemas.common import NonBlankText, PositiveInteger


class ReportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    execution_id: UUID
    document_version_id: UUID | None
    report_type: str
    version: int
    summary: str
    content: dict[str, JsonValue]
    content_schema_version: int
    generated_at: datetime


class ReportRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    execution_id: UUID
    document_version_id: UUID | None = None
    report_type: NonBlankText
    version: PositiveInteger
    summary: NonBlankText
    content: dict[str, JsonValue]
    content_schema_version: PositiveInteger
