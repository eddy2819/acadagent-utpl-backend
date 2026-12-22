"""Institutional syllabus management and curriculum coverage."""

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Query,
    status,
)

from src.api.dependencies import (
    CatalogEditor,
    CurrentUser,
    DatabaseSession,
)
from src.api.pagination import (
    DEFAULT_LIMIT,
    DEFAULT_OFFSET,
    Limit,
    Offset,
)
from src.schemas.curriculum_syllabus import (
    CurriculumSyllabusCoverage,
    InstitutionalSyllabusCreate,
    SyllabusDetail,
    SyllabusMatchRequest,
    SyllabusMatchResult,
)
from src.schemas.target_syllabus import (
    TargetSyllabusRead,
)
from src.services.academic_catalog.syllabus_coverage import (
    SyllabusCoverageService,
)
from src.services.academic_catalog.syllabus_matching import (
    SyllabusMatchingService,
)
from src.services.academic_catalog.syllabus_service import (
    SyllabusService,
)
from src.services.proposal_validation.common import (
    transaction,
)


router = APIRouter(
    prefix="/study-plans",
    tags=["Institutional syllabi"],
)


@router.get(
    "/syllabi/coverage/compare",
    response_model=list[CurriculumSyllabusCoverage],
    summary="Comparar cobertura de sílabos entre mallas",
)
def compare_syllabus_coverage(
    session: DatabaseSession,
    user: CurrentUser,
    study_plan_ids: Annotated[
        list[UUID],
        Query(
            min_length=1,
            max_length=10,
        ),
    ],
    reference_date: date | None = None,
) -> list[CurriculumSyllabusCoverage]:
    return SyllabusCoverageService(
        session
    ).compare_coverage(
        study_plan_ids=study_plan_ids,
        reference_date=reference_date or date.today(),
    )


@router.get(
    "/{study_plan_id}/syllabi/coverage",
    response_model=CurriculumSyllabusCoverage,
    summary="Consultar cobertura documental de una malla",
)
def syllabus_coverage(
    study_plan_id: UUID,
    session: DatabaseSession,
    user: CurrentUser,
    reference_date: date | None = None,
) -> CurriculumSyllabusCoverage:
    return SyllabusCoverageService(
        session
    ).coverage(
        study_plan_id=study_plan_id,
        reference_date=reference_date or date.today(),
    )


@router.post(
    "/{study_plan_id}/syllabi/match",
    response_model=SyllabusMatchResult,
    summary="Identificar asignatura correspondiente a un sílabo",
)
def match_syllabus(
    study_plan_id: UUID,
    data: SyllabusMatchRequest,
    session: DatabaseSession,
    editor: CatalogEditor,
) -> SyllabusMatchResult:
    return SyllabusMatchingService(
        session
    ).match(
        study_plan_id=study_plan_id,
        data=data,
    )


# @router.post(
#     "/{study_plan_id}/courses/{course_id}/syllabi",
#     response_model=TargetSyllabusRead,
#     status_code=status.HTTP_201_CREATED,
#     summary="Registrar un sílabo institucional revisado",
# )
# def register_syllabus(
#     study_plan_id: UUID,
#     course_id: UUID,
#     data: InstitutionalSyllabusCreate,
#     session: DatabaseSession,
#     editor: CatalogEditor,
# ) -> TargetSyllabusRead:
#     with transaction(session):
#         return SyllabusService(
#             session
#         ).register(
#             actor_id=editor.id,
#             study_plan_id=study_plan_id,
#             course_id=course_id,
#             data=data,
#         )


@router.get(
    "/{study_plan_id}/courses/{course_id}/syllabi/current",
    response_model=SyllabusDetail,
    summary="Consultar el sílabo vigente de una asignatura",
)
def current_syllabus(
    study_plan_id: UUID,
    course_id: UUID,
    session: DatabaseSession,
    user: CurrentUser,
    reference_date: date | None = None,
) -> SyllabusDetail:
    return SyllabusService(
        session
    ).current(
        study_plan_id=study_plan_id,
        course_id=course_id,
        reference_date=reference_date or date.today(),
    )


@router.get(
    "/{study_plan_id}/courses/{course_id}/syllabi/history",
    response_model=list[TargetSyllabusRead],
    summary="Consultar historial de sílabos",
)
def syllabus_history(
    study_plan_id: UUID,
    course_id: UUID,
    session: DatabaseSession,
    editor: CatalogEditor,
    offset: Offset = DEFAULT_OFFSET,
    limit: Limit = DEFAULT_LIMIT,
) -> list[TargetSyllabusRead]:
    return SyllabusService(
        session
    ).history(
        study_plan_id=study_plan_id,
        course_id=course_id,
        offset=offset,
        limit=limit,
    )


@router.patch(
    "/{study_plan_id}/courses/{course_id}/syllabi/{syllabus_id}/close",
    response_model=TargetSyllabusRead,
    summary="Cerrar el período de vigencia de un sílabo",
)
def close_syllabus_period(
    study_plan_id: UUID,
    course_id: UUID,
    syllabus_id: UUID,
    valid_until: date,
    session: DatabaseSession,
    editor: CatalogEditor,
) -> TargetSyllabusRead:
    with transaction(session):
        return SyllabusService(
            session
        ).close_period(
            actor_id=editor.id,
            study_plan_id=study_plan_id,
            course_id=course_id,
            syllabus_id=syllabus_id,
            valid_until=valid_until,
        )
