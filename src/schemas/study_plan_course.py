from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)

CourseCode = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=50,
    ),
]

CourseName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=200,
    ),
]

CurricularGroup = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=100,
    ),
]

NonNegativeDecimal = Annotated[
    Decimal,
    Field(
        ge=0,
        allow_inf_nan=False,
    ),
]

CycleNumber = Annotated[
    int,
    Field(strict=True, ge=1, le=32767),
]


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
