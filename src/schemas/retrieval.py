from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from src.schemas.common import NonBlankText, PositiveInteger, Sha256Hex


class RetrievalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    step_id: UUID
    index_profile_id: UUID
    query_hmac: str
    key_version: str
    top_k: int
    metric: str
    threshold: Decimal | None
    filters: dict[str, JsonValue]
    latency_ms: int | None
    created_at: datetime


class RetrievalRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    step_id: UUID
    index_profile_id: UUID
    query_hmac: Sha256Hex
    key_version: NonBlankText
    top_k: PositiveInteger
    metric: NonBlankText
    threshold: Annotated[Decimal, Field(allow_inf_nan=False)] | None = None
    filters: dict[str, JsonValue]
    latency_ms: Annotated[int, Field(strict=True, ge=0, le=2147483647)] | None = None
