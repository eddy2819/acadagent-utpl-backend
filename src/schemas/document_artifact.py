from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import NonBlankText, Sha256Hex


class DocumentArtifactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    processing_id: UUID
    artifact_type: str
    bucket: str
    object_key: str
    sha256: str
    size_bytes: int
    mime_type: str
    schema_version: str
    created_at: datetime


class DocumentArtifactRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    processing_id: UUID
    artifact_type: NonBlankText
    bucket: NonBlankText
    object_key: NonBlankText
    sha256: Sha256Hex
    size_bytes: int
    mime_type: NonBlankText
    schema_version: NonBlankText
