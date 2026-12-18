from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from src.schemas.common import LongText, MediumText, PositiveSmallInteger, ShortText

CourseCode = ShortText
CourseName = LongText
CurricularGroup = MediumText

NonNegativeDecimal = Annotated[
    Decimal,
    Field(
        ge=0,
        allow_inf_nan=False,
    ),
]

CycleNumber = PositiveSmallInteger


class StudyPlanCourseCreateForPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: CourseCode
    name: CourseName
    hours: NonNegativeDecimal | None = None
    credits: NonNegativeDecimal | None = None
    cycle: CycleNumber | None = None
    curricular_group: CurricularGroup | None = None


class StudyPlanCourseCreate(StudyPlanCourseCreateForPlan):
    study_plan_id: UUID


class StudyPlanCourseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    study_plan_id: UUID
    code: str
    name: str
    hours: Decimal | None
    credits: Decimal | None
    cycle: int | None
    curricular_group: str | None


class StudyPlanCourseBulkCreate(BaseModel):
    """Datos de entrada para la carga masiva de asignaturas."""

    model_config = ConfigDict(extra="forbid")

    courses: list[StudyPlanCourseCreateForPlan] = Field(
        min_length=1,
        max_length=200,
        description="Asignaturas que se registrarán en la malla curricular.",
    )

    @field_validator("courses")
    @classmethod
    def validate_unique_codes(
        cls,
        courses: list[StudyPlanCourseCreateForPlan],
    ) -> list[StudyPlanCourseCreateForPlan]:
        seen_codes: set[str] = set()
        duplicate_codes: set[str] = set()

        for course in courses:
            if course.code in seen_codes:
                duplicate_codes.add(course.code)

            seen_codes.add(course.code)

        if duplicate_codes:
            duplicates = ", ".join(sorted(duplicate_codes))

            raise ValueError(f"Existen códigos de asignaturas repetidos: {duplicates}.")

        return courses


class StudyPlanCourseBulkRead(BaseModel):
    """Resultado de la carga masiva de asignaturas."""

    study_plan_id: UUID

    received: int = Field(ge=0)
    created: int = Field(ge=0)
    skipped: int = Field(ge=0)

    skipped_codes: list[str] = Field(default_factory=list)
