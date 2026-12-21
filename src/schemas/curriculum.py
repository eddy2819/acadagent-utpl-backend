from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CurriculumBase(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        extra="forbid",
    )


class CurriculumPrerequisiteRead(CurriculumBase):
    code: str
    name: str


class CurriculumOptionRead(CurriculumBase):
    itinerary: int
    name: str

    prerequisite_code: str
    prerequisite_name: str


class CurriculumCourseRead(CurriculumBase):
    id: UUID

    code: str
    name: str

    cycle: int | None

    credits: Decimal | None
    hours: Decimal | None

    curricular_group: str | None
    curricular_unit: str | None

    prerequisites: list[CurriculumPrerequisiteRead] = Field(
        default_factory=list
    )

    options: list[CurriculumOptionRead] = Field(
        default_factory=list
    )


class CurriculumTotalsRead(CurriculumBase):
    total_courses: int

    total_credits: Decimal | None
    total_hours: Decimal | None


class CurriculumCycleRead(CurriculumBase):
    cycle: int | None

    totals: CurriculumTotalsRead

    courses: list[CurriculumCourseRead] = Field(
        default_factory=list
    )


class CurriculumPlanRead(CurriculumBase):
    id: UUID

    program_id: UUID
    program_code: str
    program_name: str

    delivery_mode_id: UUID | None
    delivery_mode: str | None

    version: str

    is_active: bool

    valid_from: date
    valid_until: date | None

    cycle_count: int | None

    graduation_language_requirement: str | None


class CurriculumSummaryRead(CurriculumBase):
    plan: CurriculumPlanRead

    totals: CurriculumTotalsRead

    available_itineraries: list[int] = Field(
        default_factory=list
    )

    courses_with_group: int
    courses_with_unit: int

    prerequisite_count: int


class CurriculumDetailRead(CurriculumBase):
    plan: CurriculumPlanRead

    totals: CurriculumTotalsRead

    available_itineraries: list[int] = Field(
        default_factory=list
    )

    selected_itinerary: int | None = None
    selected_cycle: int | None = None

    cycles: list[CurriculumCycleRead] = Field(
        default_factory=list
    )


class CurriculumListRead(CurriculumBase):
    total: int
    offset: int
    limit: int

    items: list[CurriculumSummaryRead] = Field(
        default_factory=list
    )


class CurriculumItineraryCourseRead(CurriculumBase):
    course_id: UUID

    cycle: int | None
    code: str
    name: str

    credits: Decimal | None
    hours: Decimal | None

    prerequisite_code: str
    prerequisite_name: str


class CurriculumItineraryRead(CurriculumBase):
    itinerary: int

    courses: list[CurriculumItineraryCourseRead] = Field(
        default_factory=list
    )


class CurriculumItineraryListRead(CurriculumBase):
    study_plan_id: UUID
    version: str

    total_itineraries: int

    itineraries: list[CurriculumItineraryRead] = Field(
        default_factory=list
    )
