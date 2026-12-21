"""AI privacy policy input and authorization schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
)

from src.enums import (
    AIAllowedField,
    AIExecutionMode,
    AIPrivacyReason,
    AIProcessType,
    AIRoutingDecision,
)


class AIPolicyCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    process_type: AIProcessType

    allow_cloud: StrictBool = False

    allowed_fields: frozenset[AIAllowedField] = Field(
        min_length=1
    )

    filter_version: str = Field(
        min_length=1,
        max_length=50,
    )

    valid_until: AwareDatetime | None = None


class AIPrivacyAuthorization(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    policy_id: UUID

    policy_version: int

    process_type: AIProcessType

    destination: AIExecutionMode

    decision: AIRoutingDecision

    reason: AIPrivacyReason

    filter_version: str

    authorized_fields: frozenset[AIAllowedField]

    authorized_at: datetime


class AISanitizedPayload(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        hide_input_in_errors=True,
    )

    filter_version: str

    fields: dict[str, object]
