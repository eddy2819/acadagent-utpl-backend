from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, computed_field


class IntegrityRead(BaseModel):
    version_id: UUID
    sha256: str
    size_bytes: int
    verified: Literal[True] = True


class ExtractedPage(BaseModel):
    number: int = Field(ge=1)
    text: str = Field(repr=False)


class ExtractionRead(IntegrityRead):
    engine: Literal["docling-parse"] = "docling-parse"
    engine_version: str
    pages: list[ExtractedPage] = Field(min_length=1)

    @computed_field
    @property
    def pages_without_text(self) -> list[int]:
        return [page.number for page in self.pages if not page.text.strip()]

    @computed_field
    @property
    def page_count(self) -> int:
        return len(self.pages)
