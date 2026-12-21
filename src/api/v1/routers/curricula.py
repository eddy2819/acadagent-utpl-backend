from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    HTTPException,
    Query,
    status,
)

from src.api.dependencies import (
    CurrentUser,
    DatabaseSession,
)
from src.api.pagination import (
    DEFAULT_LIMIT,
    DEFAULT_OFFSET,
    Limit,
    Offset,
)
from src.schemas.curriculum import (
    CurriculumDetailRead,
    CurriculumItineraryListRead,
    CurriculumListRead,
)
from src.schemas.curriculum_comparison import (
    CurriculumComparisonRead,
)
from src.schemas.curriculum_search import (
    CurriculumSearchRead,
)
from src.services.academic_catalog.curriculum import (
    CurriculumError,
    CurriculumService,
)
from src.services.academic_catalog.curriculum_comparison import (
    CurriculumComparisonService,
)
from src.services.academic_catalog.curriculum_search import (
    CurriculumSearchService,
)
from src.services.academic_catalog.itineraries import (
    ItineraryService,
)


router = APIRouter(
    tags=["Curricula"],
)


ProgramCode = Annotated[
    str | None,
    Query(
        min_length=1,
        max_length=50,
    ),
]

CycleNumber = Annotated[
    int | None,
    Query(ge=1),
]

ItineraryNumber = Annotated[
    int | None,
    Query(ge=1),
]

SearchQuery = Annotated[
    str,
    Query(
        min_length=2,
        max_length=150,
    ),
]


def curriculum_exception(
    error: CurriculumError,
) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail={
            "code": "invalid_curriculum_selection",
            "message": str(error),
        },
    )


@router.get(
    "/curricula",
    response_model=CurriculumListRead,
    summary="Consultar mallas curriculares",
)
def list_curricula(
    db: DatabaseSession,
    user: CurrentUser,
    program_code: ProgramCode = None,
    delivery_mode_id: UUID | None = None,
    active_only: bool = False,
    offset: Offset = DEFAULT_OFFSET,
    limit: Limit = DEFAULT_LIMIT,
) -> CurriculumListRead:
    service = CurriculumService(db)

    return service.list_plans(
        program_code=program_code,
        delivery_mode_id=delivery_mode_id,
        active_only=active_only,
        offset=offset,
        limit=limit,
    )


@router.get(
    "/study-plans/{plan_id}/curriculum",
    response_model=CurriculumDetailRead,
    summary="Consultar una malla curricular detallada",
)
def get_curriculum(
    plan_id: UUID,
    db: DatabaseSession,
    user: CurrentUser,
    cycle: CycleNumber = None,
    itinerary: ItineraryNumber = None,
) -> CurriculumDetailRead:
    service = CurriculumService(db)

    try:
        return service.detail(
            plan_id,
            cycle=cycle,
            itinerary=itinerary,
        )

    except CurriculumError as error:
        raise curriculum_exception(error) from error


@router.get(
    "/study-plans/{plan_id}/itineraries",
    response_model=CurriculumItineraryListRead,
    summary="Consultar itinerarios de una malla",
)
def list_itineraries(
    plan_id: UUID,
    db: DatabaseSession,
    user: CurrentUser,
) -> CurriculumItineraryListRead:
    service = ItineraryService(db)

    return service.list_by_plan(plan_id)


@router.get(
    "/curricula/courses/search",
    response_model=CurriculumSearchRead,
    summary="Buscar asignaturas entre mallas",
)
def search_curriculum_courses(
    q: SearchQuery,
    db: DatabaseSession,
    user: CurrentUser,
    program_code: ProgramCode = None,
    plan_id: UUID | None = None,
    cycle: CycleNumber = None,
    itinerary: ItineraryNumber = None,
    active_only: bool = False,
    offset: Offset = DEFAULT_OFFSET,
    limit: Limit = DEFAULT_LIMIT,
) -> CurriculumSearchRead:
    service = CurriculumSearchService(db)

    try:
        return service.search(
            query=q,
            program_code=program_code,
            plan_id=plan_id,
            cycle=cycle,
            itinerary=itinerary,
            active_only=active_only,
            offset=offset,
            limit=limit,
        )

    except CurriculumError as error:
        raise curriculum_exception(error) from error


@router.get(
    "/curricula/compare",
    response_model=CurriculumComparisonRead,
    summary="Comparar dos mallas curriculares",
)
def compare_curricula(
    plan_a: UUID,
    plan_b: UUID,
    db: DatabaseSession,
    user: CurrentUser,
    itinerary_a: ItineraryNumber = None,
    itinerary_b: ItineraryNumber = None,
) -> CurriculumComparisonRead:
    service = CurriculumComparisonService(db)

    try:
        return service.compare(
            plan_a=plan_a,
            plan_b=plan_b,
            itinerary_a=itinerary_a,
            itinerary_b=itinerary_b,
        )

    except CurriculumError as error:
        raise curriculum_exception(error) from error
