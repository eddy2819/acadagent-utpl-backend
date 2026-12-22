"""Versioned document extraction output and verifiable page evidence."""

from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, PositiveInt


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


AcademicField = Literal[
    "course_name",
    "course_code",
    "minimum_contents",
    "learning_outcomes",
    "competencies",
    "credits",
    "teacher_contact",
    "practical",
    "autonomous",
    "total_hours",
    "valid_from",
    "valid_until",
]


class PageFragment(Contract):
    page: PositiveInt
    text: str = Field(min_length=1, repr=False)


class AcademicFact(Contract):
    field: AcademicField
    value: str = Field(min_length=1, max_length=1200, repr=False)
    page: int = Field(strict=True, ge=1)
    quote: str = Field(min_length=1, max_length=1800, repr=False)


class FragmentOutput(Contract):
    facts: tuple[AcademicFact, ...] = Field(max_length=64, repr=False)


class Evidence(AcademicFact):
    start: int = Field(ge=0)
    end: PositiveInt
    model_call_id: UUID


class AcademicExtraction(Contract):
    document_version_id: UUID
    sha256: str
    engine_version: str
    preprocessing_version: str
    template_id: UUID
    template_version: PositiveInt
    page_count: PositiveInt
    pages_without_text: tuple[int, ...]
    model_call_ids: tuple[UUID, ...]
    evidence: tuple[Evidence, ...] = Field(repr=False)
    requires_human_review: Literal[True] = True


class SyllabusExtraction(AcademicExtraction):
    course_name: str | None
    course_code: str | None
    credits: Decimal | None
    minimum_contents: tuple[str, ...]
    learning_outcomes: tuple[str, ...]
    competencies: tuple[str, ...]
    hours_by_component: dict[str, Decimal]
    total_hours: Decimal | None
    valid_from: date | None
    valid_until: date | None
    review_reasons: tuple[str, ...]
