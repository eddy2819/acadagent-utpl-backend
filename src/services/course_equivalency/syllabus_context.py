"""Institutional target syllabus for course equivalency."""

from datetime import date
from uuid import UUID

from sqlalchemy.orm import Session

from src.services.academic_catalog.syllabus_context import (
    SyllabusContextService,
)
from src.services.proposal_validation.common import TicError


class HomologationSyllabusContext:
    def __init__(
        self,
        db: Session,
    ):
        self.syllabi = SyllabusContextService(db)

    def target(
        self,
        *,
        study_plan_id: UUID,
        course_id: UUID,
        reference_date: date,
    ) -> dict:
        records = self.syllabi.for_courses(
            study_plan_id=study_plan_id,
            course_ids=[course_id],
            reference_date=reference_date,
        )

        syllabus = records.get(
            str(course_id)
        )

        if syllabus is None:
            raise TicError(
                "target_syllabus_unavailable",
                "La asignatura de destino no dispone "
                "de un sílabo institucional aprobado.",
                409,
            )

        return {
            "target_syllabus": syllabus,

            "evaluation_policy": {
                "require_documentary_evidence": True,
                "allow_assumed_equivalence": False,
                "allow_invented_contents": False,
                "require_human_review": True,
            },
        }
