from datetime import datetime
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
)

from src.enums import DocumentProcessingStatus
from src.schemas.common import NonBlankText, PositiveInteger, Sha256Hex


class DocumentVersionCreateInternal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: UUID
    uploaded_by: UUID | None = None

    version_number: PositiveInteger

    bucket: NonBlankText
    object_key: NonBlankText
    sha256: Sha256Hex
    mime_type: NonBlankText

    size_bytes: int = Field(
        strict=True,
        gt=0,
        le=9_223_372_036_854_775_807,
    )


class DocumentVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    uploaded_by: UUID | None
    version_number: int
    sha256: str
    mime_type: str
    size_bytes: int
    created_at: datetime
    processing_status: DocumentProcessingStatus
    is_scanned: bool | None
    language_bcp47: str | None
    processing_updated_at: datetime
