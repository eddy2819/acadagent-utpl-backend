"""Deterministic syllabus matching within a study plan."""

import re
import unicodedata

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.study_plan import StudyPlan
from src.models.study_plan_course import StudyPlanCourse
from src.schemas.curriculum_syllabus import (
    SyllabusCourseCandidate,
    SyllabusMatchRequest,
    SyllabusMatchResult,
)
from src.services.proposal_validation.common import missing
from src.schemas.syllabus_extraction import (
    SyllabusExtraction,
)


def normalize_course_name(value: str) -> str:
    normalized = unicodedata.normalize(
        "NFKD",
        value.casefold(),
    )

    normalized = "".join(
        character
        for character in normalized
        if not unicodedata.combining(character)
    )

    return re.sub(
        r"\s+",
        " ",
        normalized,
    ).strip()


def normalize_course_code(value: str) -> str:
    return unicodedata.normalize(
        "NFKC",
        value,
    ).strip().upper()


class SyllabusMatchingService:
    def __init__(
        self,
        db: Session,
    ):
        self.db = db

    def match(
        self,
        *,
        study_plan_id: UUID,
        data: SyllabusMatchRequest,
    ) -> SyllabusMatchResult:
        plan = self.db.get(
            StudyPlan,
            study_plan_id,
        )

        if plan is None:
            raise missing()

        statement = (
            select(StudyPlanCourse)
            .where(
                StudyPlanCourse.study_plan_id
                == study_plan_id
            )
            .order_by(
                StudyPlanCourse.cycle.asc().nulls_last(),
                StudyPlanCourse.code,
            )
        )

        courses = self.db.scalars(statement)

        candidates = []

        for course in courses:
            candidate = self._evaluate(
                plan=plan,
                course=course,
                data=data,
            )

            if candidate is not None:
                candidates.append(candidate)

        if not candidates:
            status = "not_found"

        elif len(candidates) > 1:
            status = "ambiguous"

        elif candidates[0].warnings:
            status = "conflict"

        else:
            status = "matched"

        return SyllabusMatchResult(
            status=status,
            candidates=candidates,
        )

    @staticmethod
    def _evaluate(
        *,
        plan: StudyPlan,
        course: StudyPlanCourse,
        data: SyllabusMatchRequest,
    ) -> SyllabusCourseCandidate | None:
        code_match = bool(
            data.course_code
            and normalize_course_code(
                data.course_code
            ) == normalize_course_code(
                course.code
            )
        )

        name_match = bool(
            data.course_name
            and normalize_course_name(
                data.course_name
            ) == normalize_course_name(
                course.name
            )
        )

        if not code_match and not name_match:
            return None

        warnings = []

        if code_match and name_match:
            match_type = "exact_code_and_name"

        elif code_match:
            match_type = "exact_code"

        else:
            match_type = "exact_name"

        if data.course_code and not code_match:
            warnings.append(
                "course_code_mismatch"
            )

        if data.course_name and not name_match:
            warnings.append(
                "course_name_mismatch"
            )

        if (
            data.credits is not None
            and course.credits is not None
            and data.credits != course.credits
        ):
            warnings.append(
                "credits_mismatch"
            )

        if (
            data.total_hours is not None
            and course.hours is not None
            and data.total_hours != course.hours
        ):
            warnings.append(
                "hours_mismatch"
            )

        return SyllabusCourseCandidate(
            study_plan_id=plan.id,
            study_plan_version=plan.version,
            study_plan_active=plan.is_active,
            study_plan_course_id=course.id,
            course_code=course.code,
            course_name=course.name,
            cycle=course.cycle,
            credits=course.credits,
            hours=course.hours,
            match_type=match_type,
            warnings=warnings,
        )
    def match_extraction(
        self,
        *,
        study_plan_id: UUID,
        extraction: SyllabusExtraction,
    ) -> SyllabusMatchResult:
        if not (
            extraction.course_code
            or extraction.course_name
        ):
            return SyllabusMatchResult(
                status="not_found",
                candidates=[],
            )

        result = self.match(
            study_plan_id=study_plan_id,

            data=SyllabusMatchRequest(
                course_code=extraction.course_code,
                course_name=extraction.course_name,
                credits=extraction.credits,
                total_hours=extraction.total_hours,
            ),
        )

        if (
            extraction.review_reasons
            and result.status == "matched"
        ):
            return result.model_copy(
                update={
                    "status": "conflict"
                }
            )

        return result
