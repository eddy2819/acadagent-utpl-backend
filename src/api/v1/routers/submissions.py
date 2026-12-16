from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, Response, UploadFile, status

from src.api.dependencies import CurrentUser, DatabaseSession
from src.api.pagination import DEFAULT_LIMIT, DEFAULT_OFFSET, Limit, Offset
from src.schemas.document import DocumentTitle, DocumentType
from src.schemas.document_version import DocumentVersionRead
from src.schemas.submission import SubmissionRead
from src.schemas.submission_document import (
    SubmissionAttachmentRead,
    SubmissionDocumentCreate,
    SubmissionDocumentRead,
)
from src.services.documents.service import upload_new_document
from src.services.submissions import service

router = APIRouter(tags=["Entregas y adjuntos"])


@router.post(
    "/case-files/{case_file_id}/submissions", status_code=status.HTTP_201_CREATED
)
def create_draft(
    case_file_id: UUID, session: DatabaseSession, user: CurrentUser
) -> SubmissionRead:
    """Crear el borrador del expediente propio con numeración automática."""
    return SubmissionRead.model_validate(
        service.create_draft(session, user.id, case_file_id)
    )


@router.get("/case-files/{case_file_id}/submissions")
def list_submissions(
    case_file_id: UUID,
    session: DatabaseSession,
    user: CurrentUser,
    offset: Offset = DEFAULT_OFFSET,
    limit: Limit = DEFAULT_LIMIT,
) -> list[SubmissionRead]:
    return [
        SubmissionRead.model_validate(item)
        for item in service.list_submissions(
            session, user.id, case_file_id, offset, limit
        )
    ]


@router.get("/submissions/{submission_id}")
def get_submission(
    submission_id: UUID, session: DatabaseSession, user: CurrentUser
) -> SubmissionRead:
    return SubmissionRead.model_validate(
        service.get_submission(session, user.id, submission_id)
    )


@router.post("/submissions/{submission_id}/pdfs", status_code=status.HTTP_201_CREATED)
def upload_pdf(
    submission_id: UUID,
    session: DatabaseSession,
    user: CurrentUser,
    title: Annotated[DocumentTitle, Form()],
    document_type: Annotated[DocumentType, Form()],
    file: Annotated[UploadFile, File()],
) -> DocumentVersionRead:
    """Guardar un PDF nuevo en MinIO y asociar su versión al borrador en una transacción SQL."""
    draft = service.get_submission(session, user.id, submission_id, edit=True)
    version = upload_new_document(
        session,
        user.id,
        draft.case_file_id,
        document_type,
        title,
        file.file,
        submission_id=submission_id,
    )
    return DocumentVersionRead.model_validate(version)


@router.get("/submissions/{submission_id}/documents")
def list_attachments(
    submission_id: UUID,
    session: DatabaseSession,
    user: CurrentUser,
    offset: Offset = DEFAULT_OFFSET,
    limit: Limit = DEFAULT_LIMIT,
) -> list[SubmissionAttachmentRead]:
    """Consultar las versiones exactas adjuntas. Usa version.id para la descarga."""
    return [
        SubmissionAttachmentRead.model_validate(item)
        for item in service.list_attachments(
            session, user.id, submission_id, offset, limit
        )
    ]


@router.post(
    "/submissions/{submission_id}/documents", status_code=status.HTTP_201_CREATED
)
def attach_version(
    submission_id: UUID,
    data: SubmissionDocumentCreate,
    session: DatabaseSession,
    user: CurrentUser,
) -> SubmissionDocumentRead:
    """Reutilizar una versión del mismo expediente sin copiar el PDF."""
    return SubmissionDocumentRead.model_validate(
        service.attach_version(
            session, user.id, submission_id, data.document_version_id
        )
    )


@router.delete(
    "/submissions/{submission_id}/documents/{version_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def detach_version(
    submission_id: UUID, version_id: UUID, session: DatabaseSession, user: CurrentUser
) -> Response:
    """Retirar el adjunto del borrador conservando el PDF y su historial."""
    service.detach_version(session, user.id, submission_id, version_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
