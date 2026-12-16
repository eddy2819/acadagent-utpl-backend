from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import NonBlankText, Sha256Hex


class ExecutionInputRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    execution_id: UUID
    schema_version: str
    code_commit: str
    cutoff_date: date
    manifest_hash: str
    frozen_at: datetime


class ExecutionInputRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    execution_id: UUID
    schema_version: NonBlankText
    code_commit: NonBlankText
    cutoff_date: date
    manifest_hash: Sha256Hex
