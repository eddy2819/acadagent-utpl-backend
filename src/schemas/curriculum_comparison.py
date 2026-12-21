from pydantic import BaseModel, Field

from src.schemas.curriculum import (
    CurriculumCourseRead,
    CurriculumPlanRead,
    CurriculumTotalsRead,
)


class CurriculumCourseMatch(BaseModel):
    course_a: CurriculumCourseRead
    course_b: CurriculumCourseRead

    differences: list[str] = Field(
        default_factory=list
    )


class CurriculumComparisonSummary(BaseModel):
    matching_courses: int

    exclusive_courses_a: int
    exclusive_courses_b: int

    courses_with_differences: int

    ambiguous_names: int


class CurriculumComparisonRead(BaseModel):
    plan_a: CurriculumPlanRead
    plan_b: CurriculumPlanRead

    totals_a: CurriculumTotalsRead
    totals_b: CurriculumTotalsRead

    itinerary_a: int | None = None
    itinerary_b: int | None = None

    available_itineraries_a: list[int] = Field(
        default_factory=list
    )

    available_itineraries_b: list[int] = Field(
        default_factory=list
    )

    summary: CurriculumComparisonSummary

    matches: list[CurriculumCourseMatch] = Field(
        default_factory=list
    )

    only_in_a: list[CurriculumCourseRead] = Field(
        default_factory=list
    )

    only_in_b: list[CurriculumCourseRead] = Field(
        default_factory=list
    )

    ambiguous_course_names: list[str] = Field(
        default_factory=list
    )

    comparison_method: str = "normalized_course_name"

    official_equivalence: bool = False
