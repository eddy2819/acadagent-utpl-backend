"""Internal review contracts. Operational identifiers remain outside the model payload."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from src.enums import AINode, AIReviewDecision, AIReviewStatus

Key = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]
Reference = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]


class Contract(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, hide_input_in_errors=True, allow_inf_nan=False
    )


class AcademicClaim(Contract):
    criterion: Key
    value: str | int | float | bool = Field(repr=False, union_mode="smart")
    evidence_refs: tuple[Reference, ...] = Field(max_length=100)


class AcademicOutput(Contract):
    """Common projection required in evaluation_results of a specialist."""

    claims: tuple[AcademicClaim, ...] = Field(min_length=1, max_length=500)


class ReviewScope(Contract):
    target_call_id: UUID
    target_node: AINode
    scope_key: str
    cycle: int = Field(ge=0)
    final: bool
    missing_criteria: tuple[str, ...] = ()
    issues: tuple[str, ...]
    evidence_count: int = Field(ge=0)
    policy_hash: str
    rule_version_id: UUID
    rubric_version_id: UUID | None


class ReviewOutcome(Contract):
    status: AIReviewStatus
    decision: AIReviewDecision
    cycle: int = Field(ge=0)
    reasons: tuple[str, ...]
    missing_criteria: tuple[str, ...] = ()
    requires_human: bool
    automatic_approval: Literal[False] = False
