from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status
from sqlalchemy import select

from src.api.dependencies import (
    CatalogEditor,
    CurrentUser,
    DatabaseSession,
)
from src.api.pagination import DEFAULT_LIMIT, DEFAULT_OFFSET, Limit, Offset
from src.models import CoursePrerequisite
from src.schemas.academic_requirements import AcademicRequirements
from src.schemas.study_plan import StudyPlanByIdCreate, StudyPlanCreate, StudyPlanRead
from src.schemas.study_plan_course import (
    StudyPlanCourseBulkCreate,
    StudyPlanCourseBulkRead,
    StudyPlanCourseCreateForPlan,
    StudyPlanCourseRead,
)
from src.services.academic_catalog.prerequisites import (
    add_prerequisite,
    initialize_requirements,
)
from src.services.academic_catalog.service import (
    create_study_plan,
    create_study_plan_course,
    create_study_plan_courses_bulk,
    get_study_plan,
    list_study_plan_courses,
    list_study_plans,
)
from src.services.proposal_validation.common import transaction

routerStudyPlans = APIRouter(
    prefix="/study-plans",
    tags=["Academic catalog"],
)


@routerStudyPlans.put("/{study_plan_id}/requirements", response_model=StudyPlanRead)
def initialize_plan_requirements(
    study_plan_id: UUID,
    data: AcademicRequirements,
    session: DatabaseSession,
    editor: CatalogEditor,
):
    with transaction(session):
        return initialize_requirements(session, editor.id, study_plan_id, data)


@routerStudyPlans.get("/{study_plan_id}/prerequisites")
def prerequisites(study_plan_id: UUID, session: DatabaseSession, user: CurrentUser):
    get_study_plan(session, study_plan_id)
    return [
        dict(row)
        for row in session.execute(
            select(
                CoursePrerequisite.course_id, CoursePrerequisite.prerequisite_id
            ).where(CoursePrerequisite.study_plan_id == study_plan_id)
        ).mappings()
    ]


@routerStudyPlans.put(
    "/{study_plan_id}/courses/{course_id}/prerequisites/{prerequisite_id}",
    status_code=204,
)
def set_prerequisite(
    study_plan_id: UUID,
    course_id: UUID,
    prerequisite_id: UUID,
    session: DatabaseSession,
    editor: CatalogEditor,
):
    with transaction(session):
        add_prerequisite(session, study_plan_id, course_id, prerequisite_id)


ProgramCodeFilter = Annotated[
    str | None,
    Query(min_length=1, max_length=50),
]


@routerStudyPlans.post(
    "",
    response_model=StudyPlanRead,
    status_code=status.HTTP_201_CREATED,
)
def create_plan(
    data: StudyPlanCreate | StudyPlanByIdCreate,
    session: DatabaseSession,
    editor: CatalogEditor,
) -> StudyPlanRead:
    study_plan = create_study_plan(session, data)

    return StudyPlanRead.model_validate(study_plan)


@routerStudyPlans.get(
    "",
    response_model=list[StudyPlanRead],
)
def list_plans(
    session: DatabaseSession,
    user: CurrentUser,
    offset: Offset = DEFAULT_OFFSET,
    limit: Limit = DEFAULT_LIMIT,
    program_code: ProgramCodeFilter = None,
) -> list[StudyPlanRead]:
    study_plans = list_study_plans(
        session=session,
        offset=offset,
        limit=limit,
        program_code=program_code,
    )

    return [StudyPlanRead.model_validate(plan) for plan in study_plans]


@routerStudyPlans.get(
    "/{study_plan_id}",
    response_model=StudyPlanRead,
)
def read_plan(
    study_plan_id: UUID,
    session: DatabaseSession,
    user: CurrentUser,
) -> StudyPlanRead:
    study_plan = get_study_plan(session, study_plan_id)

    return StudyPlanRead.model_validate(study_plan)


@routerStudyPlans.post(
    "/{study_plan_id}/courses",
    response_model=StudyPlanCourseRead,
    status_code=status.HTTP_201_CREATED,
)
def create_course(
    study_plan_id: UUID,
    data: StudyPlanCourseCreateForPlan,
    session: DatabaseSession,
    editor: CatalogEditor,
) -> StudyPlanCourseRead:
    course = create_study_plan_course(
        session=session,
        study_plan_id=study_plan_id,
        data=data,
    )

    return StudyPlanCourseRead.model_validate(course)


@routerStudyPlans.post(
    "/{study_plan_id}/courses/bulk",
    response_model=StudyPlanCourseBulkRead,
    status_code=status.HTTP_200_OK,
    summary="Carga masiva de asignaturas",
    description=(
        "Registra múltiples asignaturas en una malla curricular "
        "mediante una única transacción. Omite asignaturas idénticas "
        "y cancela la operación si encuentra datos incompatibles."
    ),
)
def create_courses_bulk(
    study_plan_id: UUID,
    data: StudyPlanCourseBulkCreate,
    session: DatabaseSession,
    editor: CatalogEditor,
) -> StudyPlanCourseBulkRead:
    return create_study_plan_courses_bulk(
        session=session,
        study_plan_id=study_plan_id,
        data=data,
    )


@routerStudyPlans.get(
    "/{study_plan_id}/courses",
    response_model=list[StudyPlanCourseRead],
)
def list_courses(
    study_plan_id: UUID,
    session: DatabaseSession,
    user: CurrentUser,
    offset: Offset = DEFAULT_OFFSET,
    limit: Limit = DEFAULT_LIMIT,
) -> list[StudyPlanCourseRead]:
    courses = list_study_plan_courses(
        session=session,
        study_plan_id=study_plan_id,
        offset=offset,
        limit=limit,
    )

    return [StudyPlanCourseRead.model_validate(course) for course in courses]
