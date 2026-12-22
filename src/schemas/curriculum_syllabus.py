"""Contracts for institutional syllabus and curriculum integration."""

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    model_validator,
)

from src.schemas.syllabus_extraction import AcademicFact
from src.schemas.target_syllabus import TargetSyllabusRead


NonBlankText = Annotated[
    str,
    Field(
        min_length=1,
        max_length=300,
    ),
]


class SyllabusContract(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
    )


class SyllabusMatchRequest(SyllabusContract):
    course_code: NonBlankText | None = None

    course_name: NonBlankText | None = None

    credits: Decimal | None = Field(
        default=None,
        ge=0,
        allow_inf_nan=False,
    )

    total_hours: Decimal | None = Field(
        default=None,
        ge=0,
        allow_inf_nan=False,
    )

    @model_validator(mode="after")
    def validate_identification(self) -> Self:
        if not (
            (self.course_code or "").strip()
            or (self.course_name or "").strip()
        ):
            raise ValueError(
                "Se requiere código o nombre de asignatura."
            )

        return self


class SyllabusCourseCandidate(SyllabusContract):
    study_plan_id: UUID

    study_plan_version: str

    study_plan_active: bool

    study_plan_course_id: UUID

    course_code: str

    course_name: str

    cycle: int | None

    credits: Decimal | None

    hours: Decimal | None

    match_type: Literal[
        "exact_code_and_name",
        "exact_code",
        "exact_name",
    ]

    warnings: list[str] = Field(
        default_factory=list
    )


class SyllabusMatchResult(SyllabusContract):
    status: Literal[
        "matched",
        "ambiguous",
        "conflict",
        "not_found",
    ]

    candidates: list[SyllabusCourseCandidate]

    requires_human_review: Literal[True] = True


class InstitutionalSyllabusCreate(SyllabusContract):
    academic_source_id: UUID

    document_version_id: UUID

    document_sha256: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )

    valid_from: date

    valid_until: date | None = None

    facts: list[AcademicFact] = Field(
        min_length=1,
        max_length=2000,
        repr=False,
    )

    reviewed: StrictBool

    @model_validator(mode="after")
    def validate_registration(self) -> Self:
        if not self.reviewed:
            raise ValueError(
                "El sílabo requiere revisión humana."
            )

        if (
            self.valid_until is not None
            and self.valid_until < self.valid_from
        ):
            raise ValueError(
                "El período de vigencia es inválido."
            )

        return self


class SyllabusDetail(SyllabusContract):
    study_plan_id: UUID

    study_plan_version: str

    study_plan_active: bool

    study_plan_course_id: UUID

    course_code: str

    course_name: str

    cycle: int | None

    syllabus: TargetSyllabusRead


class SyllabusCourseCoverage(SyllabusContract):
    study_plan_course_id: UUID

    course_code: str

    course_name: str

    cycle: int | None

    syllabus_count: int

    current_syllabus_id: UUID | None

    status: Literal[
        "available",
        "missing",
        "out_of_period",
        "source_unavailable",
        "conflict",
    ]


class CurriculumSyllabusCoverage(SyllabusContract):
    study_plan_id: UUID

    study_plan_version: str

    study_plan_active: bool

    reference_date: date

    total_courses: int

    courses_with_syllabus: int

    courses_without_current_syllabus: int

    coverage_percentage: float

    courses: list[SyllabusCourseCoverage]
