from hashlib import sha256
from typing import Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from src.schemas.common import NonBlankText, PositiveInteger, Sha256Hex


class SourceFragmentCreateInternal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_version_id: UUID
    processing_id: UUID | None = None

    page_start: PositiveInteger | None = None
    page_end: PositiveInteger | None = None
    locator: NonBlankText | None = None

    sequence_number: PositiveInteger

    # Preservamos el texto exacto: no aplicamos strip automáticamente.
    text: str = Field(min_length=1)
    text_sha256: Sha256Hex
    extractor_version: NonBlankText

    @model_validator(mode="after")
    def validate_fragment(self) -> Self:
        if not self.text.strip():
            raise ValueError("text must contain non-whitespace characters.")

        if self.page_start is None and self.locator is None:
            raise ValueError("page_start or locator is required.")

        if self.page_end is not None:
            if self.page_start is None:
                raise ValueError("page_end requires page_start.")

            if self.page_end < self.page_start:
                raise ValueError(
                    "page_end must be greater than or equal to page_start."
                )

        expected_hash = sha256(self.text.encode("utf-8")).hexdigest()

        if self.text_sha256 != expected_hash:
            raise ValueError("text_sha256 does not match text.")

        return self


class SourceFragmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_version_id: UUID
    processing_id: UUID | None
    page_start: int | None
    page_end: int | None
    locator: str | None
    sequence_number: int
    text: str
    text_sha256: str
    extractor_version: str
