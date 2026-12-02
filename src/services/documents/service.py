import logging
from hashlib import sha256
from typing import BinaryIO
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.config import get_settings
from src.enums import DocumentProcessingStatus
from src.integrations.minio_client import (
    StorageUnavailableError,
    get_pdf,
    put_pdf,
)
from src.models.case_file import CaseFile
from src.models.document import Document
from src.models.document_version import DocumentVersion
from src.tools.validate_document import read_and_validate_pdf

logger = logging.getLogger(__name__)


class DocumentAccessError(Exception):
    pass


def get_owned_case_file(
    session: Session,
    case_file_id: UUID,
    user_id: UUID,
) -> CaseFile:
    case_file = session.scalar(
        select(CaseFile).where(
            CaseFile.id == case_file_id,
            CaseFile.applicant_id == user_id,
        )
    )

    if case_file is None:
        raise DocumentAccessError()

    return case_file


def get_owned_document(
    session: Session,
    document_id: UUID,
    user_id: UUID,
    lock: bool = False,
) -> Document:
    statement = (
        select(Document)
        .join(CaseFile, Document.case_file_id == CaseFile.id)
        .where(
            Document.id == document_id,
            CaseFile.applicant_id == user_id,
        )
    )

    if lock:
        statement = statement.with_for_update(of=Document)

    document = session.scalar(statement)

    if document is None:
        raise DocumentAccessError()

    return document


def persist_version(
    session: Session,
    document: Document,
    user_id: UUID,
    content: bytes,
    version_number: int,
) -> DocumentVersion:
    settings = get_settings()
    version_id = uuid4()

    object_key = (
        f"case-files/{document.case_file_id}/"
        f"documents/{document.id}/"
        f"versions/{version_id}.pdf"
    )

    version = DocumentVersion(
        id=version_id,
        document_id=document.id,
        uploaded_by=user_id,
        version_number=version_number,
        bucket=settings.minio_bucket,
        object_key=object_key,
        sha256=sha256(content).hexdigest(),
        mime_type="application/pdf",
        size_bytes=len(content),
        processing_status=DocumentProcessingStatus.PENDING,
    )

    storage_attempted = False

    try:
        session.add(version)

        # Validar las restricciones SQL antes de subir el objeto.
        session.flush()

        storage_attempted = True
        put_pdf(
            bucket=version.bucket,
            object_key=version.object_key,
            content=content,
        )

        session.commit()

    except Exception:
        session.rollback()

        if storage_attempted:
            # PostgreSQL y MinIO no comparten una transacción.
            # Una caída puede dejar un objeto pendiente de conciliación.
            logger.error(
                "Upload requires reconciliation: version_id=%s",
                version_id,
            )

        raise

    session.refresh(version)
    return version


def upload_new_document(
    session: Session,
    user_id: UUID,
    case_file_id: UUID,
    document_type: str,
    title: str,
    stream: BinaryIO,
) -> DocumentVersion:
    try:
        get_owned_case_file(session, case_file_id, user_id)

        settings = get_settings()
        content = read_and_validate_pdf(
            stream=stream,
            max_bytes=settings.max_pdf_upload_bytes,
            max_pages=settings.max_pdf_pages,
        )

        document = Document(
            id=uuid4(),
            case_file_id=case_file_id,
            document_type=document_type,
            title=title,
        )

        session.add(document)
        session.flush()

        return persist_version(
            session=session,
            document=document,
            user_id=user_id,
            content=content,
            version_number=1,
        )

    except Exception:
        session.rollback()
        raise


def upload_new_version(
    session: Session,
    user_id: UUID,
    document_id: UUID,
    stream: BinaryIO,
) -> DocumentVersion:
    try:
        # Primero comprobar acceso, antes de analizar el archivo.
        get_owned_document(session, document_id, user_id)

        settings = get_settings()
        content = read_and_validate_pdf(
            stream=stream,
            max_bytes=settings.max_pdf_upload_bytes,
            max_pages=settings.max_pdf_pages,
        )

        # Serializar la numeración de versiones del mismo documento.
        document = get_owned_document(
            session,
            document_id,
            user_id,
            lock=True,
        )

        last_number = session.scalar(
            select(func.max(DocumentVersion.version_number)).where(
                DocumentVersion.document_id == document.id
            )
        )

        return persist_version(
            session=session,
            document=document,
            user_id=user_id,
            content=content,
            version_number=(last_number or 0) + 1,
        )

    except Exception:
        session.rollback()
        raise


def list_documents(
    session: Session,
    user_id: UUID,
    case_file_id: UUID,
    offset: int,
    limit: int,
) -> list[Document]:
    get_owned_case_file(session, case_file_id, user_id)

    return list(
        session.scalars(
            select(Document)
            .where(Document.case_file_id == case_file_id)
            .order_by(Document.id)
            .offset(offset)
            .limit(limit)
        ).all()
    )


def list_versions(
    session: Session,
    user_id: UUID,
    document_id: UUID,
    offset: int,
    limit: int,
) -> list[DocumentVersion]:
    get_owned_document(session, document_id, user_id)

    return list(
        session.scalars(
            select(DocumentVersion)
            .where(DocumentVersion.document_id == document_id)
            .order_by(DocumentVersion.version_number.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )


def download_version(
    session: Session,
    user_id: UUID,
    version_id: UUID,
) -> tuple[bytes, str]:
    version = session.scalar(
        select(DocumentVersion)
        .join(
            Document,
            DocumentVersion.document_id == Document.id,
        )
        .join(
            CaseFile,
            Document.case_file_id == CaseFile.id,
        )
        .where(
            DocumentVersion.id == version_id,
            CaseFile.applicant_id == user_id,
        )
    )

    if version is None:
        raise DocumentAccessError()

    settings = get_settings()

    if version.size_bytes > settings.max_pdf_upload_bytes:
        raise StorageUnavailableError(
            "El archivo supera el límite de descarga de esta demo."
        )

    content = get_pdf(
        bucket=version.bucket,
        object_key=version.object_key,
        expected_size=version.size_bytes,
    )

    if sha256(content).hexdigest() != version.sha256:
        raise StorageUnavailableError("El archivo almacenado no coincide con su hash.")

    filename = f"{version.document_id}-v{version.version_number}.pdf"
    return content, filename
