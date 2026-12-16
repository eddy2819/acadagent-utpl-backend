from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.common import PositiveInteger


class SearchResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    retrieval_id: UUID
    index_profile_id: UUID
    fragment_id: UUID
    position: int
    score: Decimal


class SearchResultRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    retrieval_id: UUID
    index_profile_id: UUID
    fragment_id: UUID
    position: PositiveInteger
    score: Annotated[Decimal, Field(allow_inf_nan=False)]
