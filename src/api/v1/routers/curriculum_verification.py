from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Path, status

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
from src.schemas.academic_source import (
    AcademicSourceRead,
)
from src.schemas.curriculum import (
    CurriculumDetailRead,
)
from src.schemas.curriculum_verification import (
    AcademicSourceCreate,
    CurriculumReviewCreate,
    CurriculumReviewHistoryRead,
    CurriculumReviewRead,
    CurriculumVerificationRead,
)
from src.services.academic_catalog.academic_sources import (
    AcademicSourceService,
)
from src.services.academic_catalog.curriculum_verification import (
    CurriculumVerificationService,
)
from src.services.proposal_validation.common import (
    transaction,
)


router = APIRouter(
    tags=["Curriculum verification"],
)


@router.post(
    "/academic-sources",
    response_model=AcademicSourceRead,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar una fuente académica institucional",
)
def create_academic_source(
    data: AcademicSourceCreate,
    db: DatabaseSession,
    user: CatalogEditor,
) -> AcademicSourceRead:
    service = AcademicSourceService(db)

    with transaction(db):
        source = service.create(
            actor_id=user.id,
            data=data,
        )

        return AcademicSourceRead.model_validate(
            source
        )


@router.get(
    "/academic-sources/{source_id}",
    response_model=AcademicSourceRead,
    summary="Consultar una fuente académica",
)
def get_academic_source(
    source_id: UUID,
    db: DatabaseSession,
    user: CatalogEditor,
) -> AcademicSourceRead:
    service = AcademicSourceService(db)

    source = service.get(source_id)

    return AcademicSourceRead.model_validate(
        source
    )


@router.get(
    "/study-plans/{plan_id}/verification",
    response_model=CurriculumVerificationRead,
    summary="Consultar el estado de verificación curricular",
)
def get_curriculum_verification(
    plan_id: UUID,
    db: DatabaseSession,
    user: CurrentUser,
) -> CurriculumVerificationRead:
    service = CurriculumVerificationService(db)

    return service.inspect(plan_id)


@router.post(
    "/study-plans/{plan_id}/reviews",
    response_model=CurriculumReviewRead,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar una revisión curricular",
)
def create_curriculum_review(
    plan_id: UUID,
    data: CurriculumReviewCreate,
    db: DatabaseSession,
    user: CatalogEditor,
) -> CurriculumReviewRead:
    service = CurriculumVerificationService(db)

    with transaction(db):
        return service.create_review(
            plan_id=plan_id,
            actor_id=user.id,
            data=data,
        )


@router.get(
    "/study-plans/{plan_id}/reviews",
    response_model=CurriculumReviewHistoryRead,
    summary="Consultar historial de revisiones curriculares",
)
def get_curriculum_review_history(
    plan_id: UUID,
    db: DatabaseSession,
    user: CatalogEditor,
    offset: Offset = DEFAULT_OFFSET,
    limit: Limit = DEFAULT_LIMIT,
) -> CurriculumReviewHistoryRead:
    service = CurriculumVerificationService(db)

    return service.history(
        plan_id,
        offset=offset,
        limit=limit,
    )


@router.get(
    "/study-plans/{plan_id}/reviews/{revision_number}/snapshot",
    response_model=CurriculumDetailRead,
    summary="Consultar una revisión curricular histórica",
)
def get_curriculum_review_snapshot(
    plan_id: UUID,
    revision_number: Annotated[int, Path(ge=1)],
    db: DatabaseSession,
    user: CatalogEditor,
) -> CurriculumDetailRead:
    service = CurriculumVerificationService(db)

    return service.get_revision_snapshot(
        plan_id,
        revision_number,
    )
