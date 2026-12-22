"""Institutional syllabus coverage by curriculum."""

from datetime import date
from uuid import UUID

from sqlalchemy import (
    and_,
    func,
    select,
)
from sqlalchemy.orm import Session

from src.models.study_plan import StudyPlan
from src.models.study_plan_course import StudyPlanCourse
from src.models.target_syllabus import TargetSyllabus
from src.schemas.curriculum_syllabus import (
    CurriculumSyllabusCoverage,
    SyllabusCourseCoverage,
)
from src.services.academic_catalog.syllabus_service import (
    authorized_source_exists,
    syllabus_in_period,
)
from src.services.proposal_validation.common import missing


class SyllabusCoverageService:
    def __init__(
        self,
        db: Session,
    ):
        self.db = db

    def coverage(
        self,
        *,
        study_plan_id: UUID,
        reference_date: date,
    ) -> CurriculumSyllabusCoverage:
        plan = self.db.get(
            StudyPlan,
            study_plan_id,
        )

        if plan is None:
            raise missing()

        in_period = and_(
            *syllabus_in_period(reference_date)
        )

        available = and_(
            in_period,
            authorized_source_exists(),
        )

        statement = (
            select(
                StudyPlanCourse.id.label(
                    "course_id"
                ),

                StudyPlanCourse.code,

                StudyPlanCourse.name,

                StudyPlanCourse.cycle,

                func.count(
                    TargetSyllabus.id
                ).label("syllabus_count"),

                func.count(
                    TargetSyllabus.id
                ).filter(
                    in_period
                ).label("current_count"),

                func.array_agg(
                    TargetSyllabus.id
                ).filter(
                    available
                ).label("available_ids"),
            )
            .outerjoin(
                TargetSyllabus,
                TargetSyllabus.study_plan_course_id
                == StudyPlanCourse.id,
            )
            .where(
                StudyPlanCourse.study_plan_id
                == study_plan_id
            )
            .group_by(
                StudyPlanCourse.id,
                StudyPlanCourse.code,
                StudyPlanCourse.name,
                StudyPlanCourse.cycle,
            )
            .order_by(
                StudyPlanCourse.cycle.asc().nulls_last(),
                StudyPlanCourse.code,
            )
        )

        courses = []

        for row in self.db.execute(statement).mappings():
            available_ids = (
                row["available_ids"] or []
            )

            current_id = None

            if row["syllabus_count"] == 0:
                status = "missing"

            elif row["current_count"] == 0:
                status = "out_of_period"

            elif not available_ids:
                status = "source_unavailable"

            elif len(available_ids) > 1:
                status = "conflict"

            else:
                status = "available"

                current_id = available_ids[0]

            courses.append(
                SyllabusCourseCoverage(
                    study_plan_course_id=row["course_id"],
                    course_code=row["code"],
                    course_name=row["name"],
                    cycle=row["cycle"],
                    syllabus_count=row["syllabus_count"],
                    current_syllabus_id=current_id,
                    status=status,
                )
            )

        total = len(courses)

        completed = sum(
            course.status == "available"
            for course in courses
        )

        percentage = (
            round(
                completed * 100 / total,
                2,
            )
            if total
            else 0.0
        )

        return CurriculumSyllabusCoverage(
            study_plan_id=plan.id,
            study_plan_version=plan.version,
            study_plan_active=plan.is_active,
            reference_date=reference_date,
            total_courses=total,
            courses_with_syllabus=completed,
            courses_without_current_syllabus=(
                total - completed
            ),
            coverage_percentage=percentage,
            courses=courses,
        )

    def compare_coverage(
        self,
        *,
        study_plan_ids: list[UUID],
        reference_date: date,
    ) -> list[CurriculumSyllabusCoverage]:
        unique_ids = list(
            dict.fromkeys(study_plan_ids)
        )

        return [
            self.coverage(
                study_plan_id=study_plan_id,
                reference_date=reference_date,
            )
            for study_plan_id in unique_ids
        ]
