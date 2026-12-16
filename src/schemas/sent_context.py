from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import NonBlankText, PositiveInteger, Sha256Hex


class SentContextRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    model_call_id: UUID
    search_result_id: UUID
    citation_alias: str
    position: int
    transformation_version: str
    content_hmac: str
    fragment_id: UUID


class SentContextRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    model_call_id: UUID
    search_result_id: UUID
    citation_alias: NonBlankText
    position: PositiveInteger
    transformation_version: NonBlankText
    content_hmac: Sha256Hex
    fragment_id: UUID
