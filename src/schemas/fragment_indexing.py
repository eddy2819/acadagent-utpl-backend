from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
)

from src.schemas.common import NonBlankText, Sha256Hex


class FragmentIndexingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    fragment_id: UUID
    index_profile_id: UUID
    chroma_id: str
    indexed_text_hash: str | None
    status: str
    indexed_at: datetime | None
    error_code: str | None


class FragmentIndexingRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    fragment_id: UUID
    index_profile_id: UUID
    chroma_id: NonBlankText
    indexed_text_hash: Sha256Hex | None = None
    status: Literal["pending", "indexed", "failed"]
    indexed_at: AwareDatetime | None = None
    error_code: NonBlankText | None = None
