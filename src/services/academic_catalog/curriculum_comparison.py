import re
import unicodedata

from collections import defaultdict
from uuid import UUID

from sqlalchemy.orm import Session

from src.schemas.curriculum import (
    CurriculumCourseRead,
    CurriculumDetailRead,
)
from src.schemas.curriculum_comparison import (
    CurriculumComparisonRead,
    CurriculumComparisonSummary,
    CurriculumCourseMatch,
)
from src.services.academic_catalog.curriculum import (
    # pyrefly: ignore[missing-module-attribute]
    CurriculumError,
    # pyrefly: ignore[missing-module-attribute]
    CurriculumService,
)


def normalize_name(value: str) -> str:
    normalized = unicodedata.normalize(
        "NFKD",
        value.casefold(),
    )

    normalized = "".join(
        character
        for character in normalized
        if not unicodedata.combining(character)
    )

    normalized = re.sub(
        r"[^\w\s]",
        " ",
        normalized,
    )

    return " ".join(normalized.split())


def flatten_courses(
    curriculum: CurriculumDetailRead,
) -> list[CurriculumCourseRead]:
    return [
        course
        for cycle in curriculum.cycles
        for course in cycle.courses
    ]


def index_courses(
    courses: list[CurriculumCourseRead],
) -> dict[str, list[CurriculumCourseRead]]:
    indexed = defaultdict(list)

    for course in courses:
        key = normalize_name(course.name)
        indexed[key].append(course)

    return dict(indexed)


def prerequisite_names(
    course: CurriculumCourseRead,
) -> set[str]:
    return {
        normalize_name(prerequisite.name)
        for prerequisite in course.prerequisites
    }


def itinerary_options(
    course: CurriculumCourseRead,
) -> set[tuple[int, str, str]]:
    return {
        (
            option.itinerary,
            normalize_name(option.name),
            normalize_name(option.prerequisite_name),
        )
        for option in course.options
    }


def course_differences(
    course_a: CurriculumCourseRead,
    course_b: CurriculumCourseRead,
) -> list[str]:
    differences = []

    fields = (
        "cycle",
        "credits",
        "hours",
        "curricular_group",
        "curricular_unit",
    )

    for field in fields:
        value_a = getattr(course_a, field)
        value_b = getattr(course_b, field)

        if value_a != value_b:
            differences.append(field)

    if prerequisite_names(course_a) != prerequisite_names(
        course_b
    ):
        differences.append("prerequisites")

    if itinerary_options(course_a) != itinerary_options(
        course_b
    ):
        differences.append("itineraries")

    return differences


class CurriculumComparisonService:
    def __init__(self, db: Session):
        self.curriculum_service = CurriculumService(db)

    def compare(
        self,
        plan_a: UUID,
        plan_b: UUID,
        *,
        itinerary_a: int | None = None,
        itinerary_b: int | None = None,
    ) -> CurriculumComparisonRead:
        if (
            plan_a == plan_b
            and itinerary_a == itinerary_b
        ):
            raise CurriculumError(
                "Selecciona dos mallas o itinerarios diferentes."
            )

        curriculum_a = self.curriculum_service.detail(
            plan_a,
            itinerary=itinerary_a,
        )

        curriculum_b = self.curriculum_service.detail(
            plan_b,
            itinerary=itinerary_b,
        )

        courses_a = index_courses(
            flatten_courses(curriculum_a)
        )

        courses_b = index_courses(
            flatten_courses(curriculum_b)
        )

        matches = []
        only_in_a = []
        only_in_b = []
        ambiguous_names = []

        all_names = sorted(
            set(courses_a) | set(courses_b)
        )

        for name in all_names:
            candidates_a = courses_a.get(name, [])
            candidates_b = courses_b.get(name, [])

            if not candidates_b:
                only_in_a.extend(candidates_a)
                continue

            if not candidates_a:
                only_in_b.extend(candidates_b)
                continue

            if (
                len(candidates_a) != 1
                or len(candidates_b) != 1
            ):
                ambiguous_names.append(name)
                continue

            course_a = candidates_a[0]
            course_b = candidates_b[0]

            matches.append(
                CurriculumCourseMatch(
                    course_a=course_a,
                    course_b=course_b,
                    differences=course_differences(
                        course_a,
                        course_b,
                    ),
                )
            )

        summary = CurriculumComparisonSummary(
            matching_courses=len(matches),
            exclusive_courses_a=len(only_in_a),
            exclusive_courses_b=len(only_in_b),
            courses_with_differences=sum(
                bool(match.differences)
                for match in matches
            ),
            ambiguous_names=len(ambiguous_names),
        )

        return CurriculumComparisonRead(
            plan_a=curriculum_a.plan,
            plan_b=curriculum_b.plan,
            totals_a=curriculum_a.totals,
            totals_b=curriculum_b.totals,
            itinerary_a=itinerary_a,
            itinerary_b=itinerary_b,
            available_itineraries_a=(
                curriculum_a.available_itineraries
            ),
            available_itineraries_b=(
                curriculum_b.available_itineraries
            ),
            summary=summary,
            matches=matches,
            only_in_a=only_in_a,
            only_in_b=only_in_b,
            ambiguous_course_names=ambiguous_names,
        )
