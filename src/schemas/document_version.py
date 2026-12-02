from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)

from src.enums import DocumentProcessingStatus

NonBlankText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
    ),
]

Sha256Hex = Annotated[
    str,
    StringConstraints(
        min_length=64,
        max_length=64,
        pattern=r"^[0-9a-f]{64}$",
    ),
]


class DocumentVersionCreateInternal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: UUID
    uploaded_by: UUID | None = None

    version_number: int = Field(
        strict=True,
        ge=1,
        le=2_147_483_647,
    )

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
