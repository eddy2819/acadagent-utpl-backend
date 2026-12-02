from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from src.api.dependencies import (
    CatalogEditor,
    CurrentUser,
    DatabaseSession,
)
from src.schemas.study_plan import StudyPlanCreate, StudyPlanRead
from src.schemas.study_plan_course import (
    StudyPlanCourseCreateForPlan,
    StudyPlanCourseRead,
)
from src.services.academic_catalog.service import (
    DuplicateCourseError,
    DuplicateStudyPlanError,
    InvalidCourseCycleError,
    StudyPlanNotFoundError,
    create_study_plan,
    create_study_plan_course,
    get_study_plan,
    list_study_plan_courses,
    list_study_plans,
)

routerStudyPlans = APIRouter(
    prefix="/study-plans",
    tags=["Academic catalog"],
)

Offset = Annotated[int, Query(ge=0)]
Limit = Annotated[int, Query(ge=1, le=100)]
ProgramCodeFilter = Annotated[
    str | None,
    Query(min_length=1, max_length=50),
]


def study_plan_not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="La malla académica no existe.",
    )


@routerStudyPlans.post(
    "",
    response_model=StudyPlanRead,
    status_code=status.HTTP_201_CREATED,
)
def create_plan(
    data: StudyPlanCreate,
    session: DatabaseSession,
    editor: CatalogEditor,
) -> StudyPlanRead:
    try:
        study_plan = create_study_plan(session, data)
    except DuplicateStudyPlanError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=("Ya existe una malla con esa carrera, modalidad y versión."),
        ) from None

    return StudyPlanRead.model_validate(study_plan)


@routerStudyPlans.get(
    "",
    response_model=list[StudyPlanRead],
)
def list_plans(
    session: DatabaseSession,
    user: CurrentUser,
    offset: Offset = 0,
    limit: Limit = 20,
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
    try:
        study_plan = get_study_plan(session, study_plan_id)
    except StudyPlanNotFoundError:
        raise study_plan_not_found() from None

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
    try:
        course = create_study_plan_course(
            session=session,
            study_plan_id=study_plan_id,
            data=data,
        )
    except StudyPlanNotFoundError:
        raise study_plan_not_found() from None
    except DuplicateCourseError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe una asignatura con ese código en la malla.",
        ) from None
    except InvalidCourseCycleError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El ciclo supera el número de ciclos de la malla.",
        ) from None

    return StudyPlanCourseRead.model_validate(course)


@routerStudyPlans.get(
    "/{study_plan_id}/courses",
    response_model=list[StudyPlanCourseRead],
)
def list_courses(
    study_plan_id: UUID,
    session: DatabaseSession,
    user: CurrentUser,
    offset: Offset = 0,
    limit: Limit = 20,
) -> list[StudyPlanCourseRead]:
    try:
        courses = list_study_plan_courses(
            session=session,
            study_plan_id=study_plan_id,
            offset=offset,
            limit=limit,
        )
    except StudyPlanNotFoundError:
        raise study_plan_not_found() from None

    return [StudyPlanCourseRead.model_validate(course) for course in courses]
