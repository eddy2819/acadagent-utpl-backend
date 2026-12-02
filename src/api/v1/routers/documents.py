from contextlib import contextmanager
from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import Response

from src.api.dependencies import CurrentUser, DatabaseSession
from src.integrations.minio_client import (
    StorageUnavailableError,
    StoredObjectNotFoundError,
)
from src.schemas.document import DocumentRead
from src.schemas.document_version import DocumentVersionRead
from src.services.documents.service import (
    DocumentAccessError,
    download_version,
    list_documents,
    list_versions,
    upload_new_document,
    upload_new_version,
)
from src.tools.validate_document import (
    InvalidPdfError,
    PdfTooLargeError,
)

routerDocuments = APIRouter(tags=["Documents"])

Offset = Annotated[int, Query(ge=0)]
Limit = Annotated[int, Query(ge=1, le=100)]

TitleForm = Annotated[
    str,
    Form(min_length=1, max_length=300),
]

DocumentTypeForm = Annotated[
    str,
    Form(
        min_length=1,
        max_length=100,
        pattern=r"^[a-z][a-z0-9_]*$",
    ),
]


@contextmanager
def document_errors():
    try:
        yield

    except DocumentAccessError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recurso no encontrado.",
        ) from None

    except PdfTooLargeError as error:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=str(error),
        ) from None

    except InvalidPdfError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from None

    except StoredObjectNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El archivo registrado no está disponible.",
        ) from None

    except StorageUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No se pudo completar la operación de almacenamiento.",
        ) from None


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
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El título no puede estar vacío.",
        )

    with document_errors():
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
    offset: Offset = 0,
    limit: Limit = 20,
) -> list[DocumentRead]:
    with document_errors():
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
    with document_errors():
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
    offset: Offset = 0,
    limit: Limit = 20,
) -> list[DocumentVersionRead]:
    with document_errors():
        versions = list_versions(
            session=session,
            user_id=user.id,
            document_id=document_id,
            offset=offset,
            limit=limit,
        )

        return [DocumentVersionRead.model_validate(version) for version in versions]


@routerDocuments.get(
    "/document-versions/{version_id}/download",
    response_class=Response,
    responses={
        200: {
            "content": {"application/pdf": {}},
            "description": "Archivo PDF original.",
        }
    },
)
def download(
    version_id: UUID,
    session: DatabaseSession,
    user: CurrentUser,
) -> Response:
    with document_errors():
        content, filename = download_version(
            session=session,
            user_id=user.id,
            version_id=version_id,
        )

        return Response(
            content=content,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )
