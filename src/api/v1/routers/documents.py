from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    File,
    Form,
    UploadFile,
    status,
)
from fastapi.responses import Response

from src.api.dependencies import CurrentUser, DatabaseSession
from src.api.pagination import DEFAULT_LIMIT, DEFAULT_OFFSET, Limit, Offset
from src.config import get_settings
from src.core.constants import DOCUMENT_TITLE_LENGTH, PDF_MIME_TYPE
from src.core.exceptions import InvalidDocumentTitleError
from src.schemas.document import DocumentRead, DocumentType
from src.schemas.document_extraction import ExtractionRead, IntegrityRead
from src.schemas.document_version import DocumentVersionRead
from src.services.documents.service import (
    download_version,
    get_owned_version,
    list_documents,
    list_versions,
    read_verified_pdf,
    upload_new_document,
    upload_new_version,
)
from src.tools.extract_pdf import extract_pdf

routerDocuments = APIRouter(tags=["Documents"])


TitleForm = Annotated[str, Form(min_length=1, max_length=DOCUMENT_TITLE_LENGTH)]
DocumentTypeForm = Annotated[DocumentType, Form()]


@routerDocuments.post(
    "/case-files/{case_file_id}/documents",
    response_model=DocumentVersionRead,
    status_code=status.HTTP_201_CREATED,
)
def upload_document(
    case_file_id: UUID,
    session: DatabaseSession,
    user: CurrentUser,
    title: TitleForm,
    document_type: DocumentTypeForm,
    file: Annotated[UploadFile, File()],
) -> DocumentVersionRead:
    title = title.strip()

    if not title:
        raise InvalidDocumentTitleError()

    version = upload_new_document(
        session=session,
        user_id=user.id,
        case_file_id=case_file_id,
        document_type=document_type,
        title=title,
        stream=file.file,
    )

    return DocumentVersionRead.model_validate(version)


@routerDocuments.get(
    "/case-files/{case_file_id}/documents",
    response_model=list[DocumentRead],
)
def read_documents(
    case_file_id: UUID,
    session: DatabaseSession,
    user: CurrentUser,
    offset: Offset = DEFAULT_OFFSET,
    limit: Limit = DEFAULT_LIMIT,
) -> list[DocumentRead]:
    documents = list_documents(
        session=session,
        user_id=user.id,
        case_file_id=case_file_id,
        offset=offset,
        limit=limit,
    )

    return [DocumentRead.model_validate(document) for document in documents]


@routerDocuments.post(
    "/documents/{document_id}/versions",
    response_model=DocumentVersionRead,
    status_code=status.HTTP_201_CREATED,
)
def upload_version(
    document_id: UUID,
    session: DatabaseSession,
    user: CurrentUser,
    file: Annotated[UploadFile, File()],
) -> DocumentVersionRead:
    version = upload_new_version(
        session=session,
        user_id=user.id,
        document_id=document_id,
        stream=file.file,
    )

    return DocumentVersionRead.model_validate(version)


@routerDocuments.get(
    "/documents/{document_id}/versions",
    response_model=list[DocumentVersionRead],
)
def read_versions(
    document_id: UUID,
    session: DatabaseSession,
    user: CurrentUser,
    offset: Offset = DEFAULT_OFFSET,
    limit: Limit = DEFAULT_LIMIT,
) -> list[DocumentVersionRead]:
    versions = list_versions(
        session=session,
        user_id=user.id,
        document_id=document_id,
        offset=offset,
        limit=limit,
    )

    return [DocumentVersionRead.model_validate(version) for version in versions]


@routerDocuments.get("/document-versions/{version_id}")
def read_version(
    version_id: UUID, session: DatabaseSession, user: CurrentUser
) -> DocumentVersionRead:
    """Consultar tamaño, hash y estado de una versión sin transferir el PDF."""
    return DocumentVersionRead.model_validate(
        get_owned_version(session, user.id, version_id)
    )


@routerDocuments.get(
    "/document-versions/{version_id}/download",
    response_class=Response,
    responses={
        200: {
            "content": {PDF_MIME_TYPE: {}},
            "description": "Archivo PDF original.",
        }
    },
)
def download(
    version_id: UUID,
    session: DatabaseSession,
    user: CurrentUser,
) -> Response:
    content, filename = download_version(
        session=session,
        user_id=user.id,
        version_id=version_id,
    )

    return Response(
        content=content,
        media_type=PDF_MIME_TYPE,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@routerDocuments.post("/document-versions/{version_id}/verify")
def verify_document(
    version_id: UUID, session: DatabaseSession, user: CurrentUser, response: Response
) -> IntegrityRead:
    """Lee el PDF desde MinIO y comprueba tamaño y SHA-256 contra PostgreSQL."""
    version, content = read_verified_pdf(session, user.id, version_id)
    response.headers["Cache-Control"] = "no-store"
    return IntegrityRead(
        version_id=version_id, sha256=version.sha256, size_bytes=len(content)
    )


@routerDocuments.post("/document-versions/{version_id}/extract")
def extract_document(
    version_id: UUID, session: DatabaseSession, user: CurrentUser, response: Response
) -> ExtractionRead:
    """Vista previa de texto nativo por página. No realiza OCR ni persiste el texto."""
    version, content = read_verified_pdf(session, user.id, version_id)
    digest = version.sha256
    session.close()
    engine_version, pages = extract_pdf(content, get_settings().max_pdf_pages)
    response.headers["Cache-Control"] = "no-store"
    return ExtractionRead(
        version_id=version_id,
        sha256=digest,
        size_bytes=len(content),
        engine_version=engine_version,
        pages=pages,
    )
