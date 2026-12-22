"""Institutional syllabus administration."""

import asyncio

from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    File,
    Form,
    UploadFile,
    status,
)
from sqlalchemy import select

from src.ai.exceptions import AIError
from src.api.dependencies import (
    AIProviders,
    CatalogEditor,
    DatabaseSession,
    get_ai_session_factory,
)
from src.api.pagination import (
    DEFAULT_LIMIT,
    DEFAULT_OFFSET,
    Limit,
    Offset,
)
from src.core.exceptions import AppError
from src.models.study_plan_course import StudyPlanCourse
from src.models.syllabus_draft import SyllabusDraft
from src.schemas.syllabus_workflow import (
    InstitutionalUploadRead,
    SyllabusBulkItem,
    SyllabusBulkResult,
    SyllabusDraftApproval,
    SyllabusDraftCorrection,
    SyllabusDraftCreate,
    SyllabusDraftRead,
    SyllabusDraftRejection,
    SyllabusRevisionRead,
)
from src.services.academic_catalog.syllabus_workflow import (
    SyllabusWorkflowService,
)
from src.services.documents.institutional_extraction import (
    InstitutionalExtractionService,
)
from src.services.documents.institutional_upload import (
    InstitutionalUploadService,
)
from src.services.proposal_validation.common import (
    TicError,
    invalid,
    missing,
    transaction,
)


router = APIRouter(
    prefix="/institutional-syllabi",
    tags=["Institutional syllabus workflow"],
)


MAX_BULK_FILES = 20


@router.post(
    "/upload",
    response_model=InstitutionalUploadRead,
    status_code=status.HTTP_201_CREATED,
    summary="Cargar un sílabo institucional",
)
def upload_syllabus(
    session: DatabaseSession,
    editor: CatalogEditor,
    file: Annotated[UploadFile, File()],
    title: Annotated[
        str,
        Form(min_length=3, max_length=300),
    ],
    institutional_reference: Annotated[
        str,
        Form(min_length=5, max_length=2000),
    ],
    document_id: Annotated[
        UUID | None,
        Form(),
    ] = None,
) -> InstitutionalUploadRead:
    return InstitutionalUploadService(
        session
    ).upload(
        actor_id=editor.id,
        stream=file.file,
        title=title,
        institutional_reference=institutional_reference,
        document_id=document_id,
    )


@router.post(
    "/upload/bulk",
    response_model=SyllabusBulkResult,
    summary="Cargar varios sílabos institucionales",
)
def upload_bulk(
    editor: CatalogEditor,
    files: Annotated[
        list[UploadFile],
        File(),
    ],
    institutional_reference: Annotated[
        str,
        Form(min_length=5, max_length=2000),
    ],
) -> SyllabusBulkResult:
    if not 1 <= len(files) <= MAX_BULK_FILES:
        raise invalid(
            "La carga masiva admite entre 1 y 20 archivos."
        )

    sessions = get_ai_session_factory()

    items = []

    for position, file in enumerate(
        files,
        start=1,
    ):
        title = (
            file.filename
            or f"Sílabo institucional {position}"
        )

        try:
            with sessions() as db:
                result = InstitutionalUploadService(
                    db
                ).upload(
                    actor_id=editor.id,
                    stream=file.file,
                    title=title,
                    institutional_reference=(
                        institutional_reference
                    ),
                )

            items.append(
                SyllabusBulkItem(
                    position=position,
                    status="uploaded",
                    result=result,
                )
            )

        except AppError as error:
            items.append(
                SyllabusBulkItem(
                    position=position,
                    status="failed",
                    error_code=error.code,
                )
            )

    uploaded = sum(
        item.status == "uploaded"
        for item in items
    )

    return SyllabusBulkResult(
        total=len(files),
        uploaded=uploaded,
        failed=len(files) - uploaded,
        items=items,
    )


def _validate_draft_destination(
    data: SyllabusDraftCreate,
) -> None:
    sessions = get_ai_session_factory()

    with sessions() as db:
        course_id = db.scalar(
            select(StudyPlanCourse.id)
            .where(
                StudyPlanCourse.id
                == data.study_plan_course_id,

                StudyPlanCourse.study_plan_id
                == data.study_plan_id,
            )
        )

        if course_id is None:
            raise missing()


@router.post(
    "/drafts/extract",
    response_model=SyllabusDraftRead,
    status_code=status.HTTP_201_CREATED,
    summary="Extraer un sílabo institucional con Ollama",
)
async def extract_syllabus(
    data: SyllabusDraftCreate,
    editor: CatalogEditor,
    providers: AIProviders,
) -> SyllabusDraftRead:
    actor_id = editor.id

    sessions = get_ai_session_factory()

    await asyncio.to_thread(
        _validate_draft_destination,
        data,
    )

    service = InstitutionalExtractionService(
        sessions=sessions,
        providers=providers,
    )

    try:
        extraction = await service.extract(
            data.academic_source_id
        )

    except AIError as error:
        raise TicError(
            error.code,
            "No se pudo completar la extracción institucional.",
            422,
        ) from None

    def persist() -> SyllabusDraftRead:
        with sessions() as db:
            with transaction(db):
                return SyllabusWorkflowService(
                    db
                ).create(
                    actor_id=actor_id,
                    data=data,
                    extraction=extraction,
                )

    return await asyncio.to_thread(
        persist
    )


@router.get(
    "/drafts",
    response_model=list[SyllabusDraftRead],
    summary="Consultar borradores institucionales",
)
def list_drafts(
    session: DatabaseSession,
    editor: CatalogEditor,
    study_plan_id: UUID | None = None,
    course_id: UUID | None = None,
    draft_status: str | None = None,
    offset: Offset = DEFAULT_OFFSET,
    limit: Limit = DEFAULT_LIMIT,
) -> list[SyllabusDraftRead]:
    statement = (
        select(SyllabusDraft)
        .join(
            StudyPlanCourse,
            StudyPlanCourse.id
            == SyllabusDraft.study_plan_course_id,
        )
    )

    if study_plan_id is not None:
        statement = statement.where(
            StudyPlanCourse.study_plan_id
            == study_plan_id
        )

    if course_id is not None:
        statement = statement.where(
            SyllabusDraft.study_plan_course_id
            == course_id
        )

    if draft_status is not None:
        if draft_status not in {
            "pending_review",
            "corrected",
            "approved",
            "rejected",
        }:
            raise invalid(
                "Estado de borrador inválido."
            )

        statement = statement.where(
            SyllabusDraft.status == draft_status
        )

    statement = (
        statement
        .order_by(
            SyllabusDraft.created_at.desc(),
            SyllabusDraft.id,
        )
        .offset(offset)
        .limit(limit)
    )

    return [
        SyllabusDraftRead.model_validate(row)
        for row in session.scalars(statement)
    ]


@router.get(
    "/drafts/{draft_id}",
    response_model=SyllabusDraftRead,
    summary="Consultar detalle de borrador",
)
def get_draft(
    draft_id: UUID,
    session: DatabaseSession,
    editor: CatalogEditor,
) -> SyllabusDraftRead:
    draft = SyllabusWorkflowService(
        session
    ).get(draft_id)

    return SyllabusDraftRead.model_validate(
        draft
    )


@router.patch(
    "/drafts/{draft_id}",
    response_model=SyllabusDraftRead,
    summary="Corregir datos extraídos del sílabo",
)
def correct_draft(
    draft_id: UUID,
    data: SyllabusDraftCorrection,
    session: DatabaseSession,
    editor: CatalogEditor,
) -> SyllabusDraftRead:
    with transaction(session):
        return SyllabusWorkflowService(
            session
        ).correct(
            actor_id=editor.id,
            draft_id=draft_id,
            data=data,
        )


@router.post(
    "/drafts/{draft_id}/approve",
    response_model=SyllabusDraftRead,
    summary="Aprobar y publicar un sílabo institucional",
)
def approve_draft(
    draft_id: UUID,
    data: SyllabusDraftApproval,
    session: DatabaseSession,
    editor: CatalogEditor,
) -> SyllabusDraftRead:
    with transaction(session):
        return SyllabusWorkflowService(
            session
        ).approve(
            actor_id=editor.id,
            draft_id=draft_id,
            data=data,
        )


@router.post(
    "/drafts/{draft_id}/reject",
    response_model=SyllabusDraftRead,
    summary="Rechazar un borrador de sílabo",
)
def reject_draft(
    draft_id: UUID,
    data: SyllabusDraftRejection,
    session: DatabaseSession,
    editor: CatalogEditor,
) -> SyllabusDraftRead:
    with transaction(session):
        return SyllabusWorkflowService(
            session
        ).reject(
            actor_id=editor.id,
            draft_id=draft_id,
            data=data,
        )


@router.get(
    "/drafts/{draft_id}/history",
    response_model=list[SyllabusRevisionRead],
    summary="Consultar historial de revisiones",
)
def draft_history(
    draft_id: UUID,
    session: DatabaseSession,
    editor: CatalogEditor,
    offset: Offset = DEFAULT_OFFSET,
    limit: Limit = DEFAULT_LIMIT,
) -> list[SyllabusRevisionRead]:
    return SyllabusWorkflowService(
        session
    ).history(
        draft_id,
        offset=offset,
        limit=limit,
    )
