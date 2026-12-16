from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import NonBlankText, PositiveInteger


class IndexProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    logical_collection: str
    physical_collection: str
    embedding_provider: str
    embedding_model: str
    embedding_version: str
    dimension: int
    preprocessing_version: str
    status: str


class IndexProfileRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    logical_collection: NonBlankText
    physical_collection: NonBlankText
    embedding_provider: NonBlankText
    embedding_model: NonBlankText
    embedding_version: NonBlankText
    dimension: PositiveInteger
    preprocessing_version: NonBlankText
    status: Literal["pending", "active", "retired"]
