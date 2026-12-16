from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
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
