from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, JsonValue, PositiveInt

from src.enums import AIProcessType


class ReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    process_type: AIProcessType
    fields: dict[str, JsonValue] = Field(min_length=1, repr=False)


class ReviewDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: PositiveInt
    action: Literal["approve", "reject", "revoke"]


class ReviewRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    policy_id: UUID
    version: int
    status: Literal["blocked", "pending", "approved", "rejected", "revoked"]
    detector: str
    categories: list[str]
    scanned_at: datetime
    decided_at: datetime | None
    expires_at: datetime
    requester_id: UUID
    reviewer_id: UUID | None


class ReviewPreview(BaseModel):
    review: ReviewRead
    fields: dict[str, JsonValue] | None = Field(repr=False)
