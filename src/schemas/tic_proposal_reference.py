from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.common import NonBlankText


class TicProposalReferenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    version_id: UUID
    position: int
    citation: str
    year: int | None
    url_or_doi: str | None


class TicProposalReferenceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    citation: NonBlankText
    year: int | None = Field(default=None, strict=True, ge=1, le=9999)
    url_or_doi: NonBlankText | None = None
