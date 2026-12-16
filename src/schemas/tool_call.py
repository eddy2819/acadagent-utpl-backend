from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from src.schemas.common import NonBlankText, PositiveInteger


class ToolCallRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    step_id: UUID
    tool_name: str
    tool_version: str
    call_key: str
    attempt: int
    status: str
    output_summary: dict[str, JsonValue] | None
    latency_ms: int | None
    error_code: str | None
    created_at: datetime


class ToolCallRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    step_id: UUID
    tool_name: NonBlankText
    tool_version: NonBlankText
    call_key: NonBlankText
    attempt: PositiveInteger
    status: NonBlankText
    output_summary: dict[str, JsonValue] | None = None
    latency_ms: Annotated[int, Field(strict=True, ge=0, le=2147483647)] | None = None
    error_code: NonBlankText | None = None
