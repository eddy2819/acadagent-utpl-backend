from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.core.constants import DEFAULT_LIMIT, DEFAULT_OFFSET
from src.core.exceptions import (
    AppError,
    DuplicateCourseError,
    DuplicateStudyPlanError,
    InvalidCourseCycleError,
    StudyPlanNotFoundError,
)
from src.db.transactions import write_transaction
from src.models import AcademicProgram, DeliveryMode
from src.models.study_plan import StudyPlan
from src.models.study_plan_course import StudyPlanCourse
from src.schemas.study_plan import StudyPlanByIdCreate, StudyPlanCreate
from src.schemas.study_plan_course import (
    StudyPlanCourseBulkCreate,
    StudyPlanCourseBulkRead,
    StudyPlanCourseCreateForPlan,
)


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


class InvalidPlanCatalogError(AppError):
    status_code = 422
    code = "invalid_plan_catalog"
    detail = "Revisa la carrera y modalidad. Deben estar activas y coincidir con el catálogo."


def resolve_catalog(
    session: Session, data: StudyPlanCreate | StudyPlanByIdCreate
) -> tuple[UUID, UUID]:
    if isinstance(data, StudyPlanByIdCreate):
        program = session.get(AcademicProgram, data.program_id)
        mode = session.get(DeliveryMode, data.delivery_mode_id)
    else:
        # Compatibilidad con clientes que aún crean planes por código y modalidad.
        session.execute(
            insert(AcademicProgram)
            .values(code=data.program_code, name=data.program_name)
            .on_conflict_do_nothing(index_elements=["code"])
        )
        program = session.scalar(
            select(AcademicProgram).where(AcademicProgram.code == data.program_code)
        )
        if not program or program.name.casefold() != data.program_name.casefold():
            raise InvalidPlanCatalogError()
        session.execute(
            insert(DeliveryMode)
            .values(code="MODE_" + uuid4().hex.upper(), name=data.delivery_mode)
            .on_conflict_do_nothing()
        )
        mode = session.scalar(
            select(DeliveryMode).where(
                func.lower(DeliveryMode.name) == func.lower(data.delivery_mode)
            )
        )
    if not program or not mode or not program.is_active or not mode.is_active:
        raise InvalidPlanCatalogError()
    return program.id, mode.id


def create_study_plan(
    session: Session,
    data: StudyPlanCreate | StudyPlanByIdCreate,
) -> StudyPlan:

    try:
        with write_transaction(session):
            program_id, mode_id = resolve_catalog(session, data)
            fields = data.model_dump(
                exclude={
                    "program_code",
                    "program_name",
                    "delivery_mode",
                    "program_id",
                    "delivery_mode_id",
                }
            )
            study_plan = StudyPlan(
                program_id=program_id, delivery_mode_id=mode_id, **fields
            )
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
    statement = select(StudyPlan).join(StudyPlan.program).outerjoin(StudyPlan.mode)

    if program_code is not None:
        statement = statement.where(AcademicProgram.code == program_code)

    statement = (
        statement.order_by(
            AcademicProgram.code,
            DeliveryMode.name,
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


def _get_study_plan_for_update(
    session: Session,
    study_plan_id: UUID,
) -> StudyPlan:
    """Obtiene y bloquea la malla durante una operación de escritura."""

    study_plan = session.scalar(
        select(StudyPlan).where(StudyPlan.id == study_plan_id).with_for_update()
    )

    if study_plan is None:
        raise StudyPlanNotFoundError()

    return study_plan


def _validate_course_cycle(
    study_plan: StudyPlan,
    course: StudyPlanCourseCreateForPlan,
) -> None:
    """Comprueba que el ciclo pertenezca a la malla curricular."""

    if (
        course.cycle is not None
        and study_plan.cycle_count is not None
        and course.cycle > study_plan.cycle_count
    ):
        raise InvalidCourseCycleError()


def create_study_plan_course(
    session: Session,
    study_plan_id: UUID,
    data: StudyPlanCourseCreateForPlan,
) -> StudyPlanCourse:
    """Registra una asignatura en una malla curricular."""

    try:
        with write_transaction(session):
            study_plan = _get_study_plan_for_update(
                session=session,
                study_plan_id=study_plan_id,
            )

            _validate_course_cycle(
                study_plan=study_plan,
                course=data,
            )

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


def create_study_plan_courses_bulk(
    session: Session,
    study_plan_id: UUID,
    data: StudyPlanCourseBulkCreate,
) -> StudyPlanCourseBulkRead:
    """Registra múltiples asignaturas en una única transacción."""

    try:
        with write_transaction(session):
            study_plan = _get_study_plan_for_update(
                session=session,
                study_plan_id=study_plan_id,
            )

            for course in data.courses:
                _validate_course_cycle(
                    study_plan=study_plan,
                    course=course,
                )

            requested_codes = [course.code for course in data.courses]

            existing_courses = session.scalars(
                select(StudyPlanCourse).where(
                    StudyPlanCourse.study_plan_id == study_plan.id,
                    StudyPlanCourse.code.in_(requested_codes),
                )
            ).all()

            existing_by_code = {course.code: course for course in existing_courses}

            courses_to_create: list[StudyPlanCourse] = []
            skipped_codes: list[str] = []

            for course in data.courses:
                existing = existing_by_code.get(course.code)

                course_data = course.model_dump()

                if existing is not None:
                    has_conflict = any(
                        getattr(existing, field) != value
                        for field, value in course_data.items()
                    )

                    if has_conflict:
                        raise DuplicateCourseError()

                    skipped_codes.append(course.code)
                    continue

                courses_to_create.append(
                    StudyPlanCourse(
                        study_plan_id=study_plan.id,
                        **course_data,
                    )
                )

            if courses_to_create:
                session.add_all(courses_to_create)
                session.flush()

            result = StudyPlanCourseBulkRead(
                study_plan_id=study_plan_id,
                received=len(data.courses),
                created=len(courses_to_create),
                skipped=len(skipped_codes),
                skipped_codes=skipped_codes,
            )

    except IntegrityError as error:
        if is_unique_violation(
            error,
            "uq_study_plan_courses_study_plan_code",
        ):
            raise DuplicateCourseError() from None

        raise

    return result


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
