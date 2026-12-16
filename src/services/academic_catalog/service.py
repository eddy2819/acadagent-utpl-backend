from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.core.constants import DEFAULT_LIMIT, DEFAULT_OFFSET
from src.core.exceptions import (
    DuplicateCourseError,
    DuplicateStudyPlanError,
    InvalidCourseCycleError,
    StudyPlanNotFoundError,
)
from src.db.transactions import write_transaction
from src.models.study_plan import StudyPlan
from src.models.study_plan_course import StudyPlanCourse
from src.schemas.study_plan import StudyPlanCreate
from src.schemas.study_plan_course import StudyPlanCourseCreateForPlan


def is_unique_violation(
    error: IntegrityError,
    constraint_name: str,
) -> bool:
    original = error.orig
    sqlstate = getattr(original, "sqlstate", None)
    diagnostics = getattr(original, "diag", None)

    return (
        sqlstate == "23505"
        and getattr(diagnostics, "constraint_name", None) == constraint_name
    )


def create_study_plan(
    session: Session,
    data: StudyPlanCreate,
) -> StudyPlan:
    study_plan = StudyPlan(**data.model_dump())

    try:
        with write_transaction(session):
            session.add(study_plan)
    except IntegrityError as error:
        if is_unique_violation(
            error,
            "uq_study_plans_program_mode_version",
        ):
            raise DuplicateStudyPlanError() from None

        raise

    session.refresh(study_plan)
    return study_plan


def list_study_plans(
    session: Session,
    offset: int = DEFAULT_OFFSET,
    limit: int = DEFAULT_LIMIT,
    program_code: str | None = None,
) -> list[StudyPlan]:
    statement = select(StudyPlan)

    if program_code is not None:
        statement = statement.where(StudyPlan.program_code == program_code)

    statement = (
        statement.order_by(
            StudyPlan.program_code,
            StudyPlan.delivery_mode,
            StudyPlan.version,
            StudyPlan.id,
        )
        .offset(offset)
        .limit(limit)
    )

    return list(session.scalars(statement).all())


def get_study_plan(
    session: Session,
    study_plan_id: UUID,
) -> StudyPlan:
    study_plan = session.get(StudyPlan, study_plan_id)

    if study_plan is None:
        raise StudyPlanNotFoundError()

    return study_plan


def create_study_plan_course(
    session: Session,
    study_plan_id: UUID,
    data: StudyPlanCourseCreateForPlan,
) -> StudyPlanCourse:
    try:
        with write_transaction(session):
            # Bloquea la malla durante la validación e inserción.
            study_plan = session.scalar(
                select(StudyPlan).where(StudyPlan.id == study_plan_id).with_for_update()
            )

            if study_plan is None:
                raise StudyPlanNotFoundError()

            if (
                data.cycle is not None
                and study_plan.cycle_count is not None
                and data.cycle > study_plan.cycle_count
            ):
                raise InvalidCourseCycleError()

            course = StudyPlanCourse(
                study_plan_id=study_plan.id,
                **data.model_dump(),
            )

            session.add(course)
    except IntegrityError as error:
        if is_unique_violation(
            error,
            "uq_study_plan_courses_study_plan_code",
        ):
            raise DuplicateCourseError() from None

        raise

    session.refresh(course)
    return course


def list_study_plan_courses(
    session: Session,
    study_plan_id: UUID,
    offset: int = DEFAULT_OFFSET,
    limit: int = DEFAULT_LIMIT,
) -> list[StudyPlanCourse]:
    get_study_plan(session, study_plan_id)

    statement = (
        select(StudyPlanCourse)
        .where(StudyPlanCourse.study_plan_id == study_plan_id)
        .order_by(
            StudyPlanCourse.cycle.asc().nulls_last(),
            StudyPlanCourse.code,
            StudyPlanCourse.id,
        )
        .offset(offset)
        .limit(limit)
    )

    return list(session.scalars(statement).all())
