from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    StrictBool,
)

from src.schemas.common import NonBlankText


class ModelCallRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    routing_decision_id: UUID
    decision: str
    status: str
    latency_ms: int | None
    input_tokens: int | None
    output_tokens: int | None
    parameters: dict[str, JsonValue] | None
    seed: int | None
    hmac_key_id: str | None
    output_valid: bool | None
    error_code: str | None
    estimated_cost: Decimal | None
    currency: str | None
    tariff_version: str | None
    created_at: datetime
    temperature: Decimal | None


class ModelCallRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    routing_decision_id: UUID
    decision: Literal["allow"]
    status: NonBlankText
    latency_ms: Annotated[int, Field(strict=True, ge=0, le=2147483647)] | None = None
    input_tokens: Annotated[int, Field(strict=True, ge=0, le=2147483647)] | None = None
    output_tokens: Annotated[int, Field(strict=True, ge=0, le=2147483647)] | None = None
    parameters: dict[str, JsonValue] | None = None
    seed: int | None = None
    hmac_key_id: NonBlankText | None = None
    output_valid: StrictBool | None = None
    error_code: NonBlankText | None = None
    estimated_cost: (
        Annotated[
            Decimal, Field(ge=0, allow_inf_nan=False, max_digits=14, decimal_places=6)
        ]
        | None
    ) = None
    currency: NonBlankText | None = None
    tariff_version: NonBlankText | None = None
    temperature: Annotated[Decimal, Field(allow_inf_nan=False)] | None = None
