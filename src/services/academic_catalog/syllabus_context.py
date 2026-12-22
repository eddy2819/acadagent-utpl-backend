"""Approved syllabus context for academic AI workflows."""

from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.study_plan_course import StudyPlanCourse
from src.models.syllabus_draft import SyllabusDraft
from src.models.target_syllabus import TargetSyllabus
from src.services.academic_catalog.syllabus_service import (
    authorized_source_exists,
    syllabus_in_period,
)
from src.services.proposal_validation.common import TicError


class SyllabusContextService:
    def __init__(
        self,
        db: Session,
    ):
        self.db = db

    def for_courses(
        self,
        *,
        study_plan_id: UUID,
        course_ids: list[UUID],
        reference_date: date,
    ) -> dict[str, dict]:
        if not course_ids:
            return {}

        statement = (
            select(
                TargetSyllabus,
                SyllabusDraft,
                StudyPlanCourse,
            )
            .join(
                StudyPlanCourse,
                StudyPlanCourse.id
                == TargetSyllabus.study_plan_course_id,
            )
            .join(
                SyllabusDraft,
                SyllabusDraft.target_syllabus_id
                == TargetSyllabus.id,
            )
            .where(
                StudyPlanCourse.study_plan_id
                == study_plan_id,

                StudyPlanCourse.id.in_(
                    set(course_ids)
                ),

                SyllabusDraft.status == "approved",

                SyllabusDraft.study_plan_course_id
                == StudyPlanCourse.id,

                SyllabusDraft.document_version_id
                == TargetSyllabus.document_version_id,

                SyllabusDraft.academic_source_id
                == TargetSyllabus.academic_source_id,

                *syllabus_in_period(reference_date),

                authorized_source_exists(),
            )
            .order_by(
                StudyPlanCourse.code,
                TargetSyllabus.valid_from.desc(),
            )
        )

        result = {}

        for syllabus, draft, course in self.db.execute(
            statement
        ):
            key = str(course.id)

            if key in result:
                raise TicError(
                    "syllabus_context_conflict",
                    "Existe más de un sílabo disponible "
                    "para la asignatura.",
                )

            result[key] = {
                "syllabus_id": str(syllabus.id),

                "course_code": course.code,

                "course_name": course.name,

                "minimum_contents": (
                    syllabus.minimum_contents
                ),

                "learning_outcomes": (
                    syllabus.learning_outcomes
                ),

                "competencies": (
                    syllabus.competencies
                ),

                "hours_by_component": (
                    syllabus.hours_by_component
                ),

                "valid_from": (
                    syllabus.valid_from.isoformat()
                ),

                "valid_until": (
                    syllabus.valid_until.isoformat()
                    if syllabus.valid_until
                    else None
                ),

                "document_version_id": str(
                    syllabus.document_version_id
                ),

                "document_sha256": draft.document_sha256,

                "review_revision": draft.revision,

                "evidence_pages": sorted(
                    {
                        fact["page"]
                        for fact in draft.facts
                    }
                ),
            }

        return result
