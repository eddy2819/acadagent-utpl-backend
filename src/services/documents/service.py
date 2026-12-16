import logging
from hashlib import sha256
from typing import BinaryIO
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.config import get_settings
from src.core.constants import PDF_MIME_TYPE
from src.core.exceptions import (
    DocumentAccessError,
    DocumentIntegrityError,
    StorageUnavailableError,
)
from src.core.logging import request_id
from src.db.transactions import write_transaction
from src.enums import DocumentProcessingStatus
from src.integrations.minio_client import get_pdf, put_pdf
from src.models.audit_event import AuditEvent
from src.models.case_file import CaseFile
from src.models.document import Document
from src.models.document_version import DocumentVersion
from src.services.case_files.service import find_own_case_file
from src.services.submissions.service import link_version
from src.tools.validate_document import read_and_validate_pdf

logger = logging.getLogger(__name__)


def get_owned_case_file(
    session: Session,
    case_file_id: UUID,
    user_id: UUID,
) -> CaseFile:
    case_file = find_own_case_file(session, case_file_id, user_id)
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
        statement = statement.with_for_update(
            of=(Document, CaseFile)
        ).execution_options(populate_existing=True)

    document = session.scalar(statement)

    if document is None:
        raise DocumentAccessError()

    return document


def _upload(
    session: Session,
    user_id: UUID,
    stream: BinaryIO,
    *,
    new_document: Document | None = None,
    document_id: UUID | None = None,
    submission_id: UUID | None = None,
) -> DocumentVersion:
    settings = get_settings()
    version_id = uuid4()
    attempted = False
    try:
        with write_transaction(session):
            if new_document is not None:
                assert new_document.case_file_id is not None
                get_owned_case_file(session, new_document.case_file_id, user_id)
                document = new_document
            else:
                assert document_id is not None
                document = get_owned_document(session, document_id, user_id)

            content = read_and_validate_pdf(
                stream=stream,
                max_bytes=settings.max_pdf_upload_bytes,
                max_pages=settings.max_pdf_pages,
            )
            digest = sha256(content).hexdigest()
            case_id = document.case_file_id
            assert case_id is not None
            key = f"case-files/{case_id}/documents/{document.id}/versions/{version_id}.pdf"
            bucket = settings.minio_bucket
            attempted = True
            put_pdf(bucket=bucket, object_key=key, content=content)
            stored = get_pdf(bucket=bucket, object_key=key, expected_size=len(content))
            if sha256(stored).hexdigest() != digest:
                raise StorageUnavailableError(
                    "La copia almacenada no coincide con el original."
                )

            # Tomar el bloqueo solo tras la transferencia y revalidar la propiedad.
            if new_document is not None:
                if find_own_case_file(session, case_id, user_id, lock=True) is None:
                    raise DocumentAccessError()
                session.add(document)
                session.flush()
                number = 1
            else:
                document = get_owned_document(session, document.id, user_id, lock=True)
                if document.case_file_id != case_id:
                    raise DocumentAccessError()
                previous = session.scalar(
                    select(func.max(DocumentVersion.version_number)).where(
                        DocumentVersion.document_id == document.id
                    )
                )
                number = (previous or 0) + 1
            version = DocumentVersion(
                id=version_id,
                document_id=document.id,
                uploaded_by=user_id,
                version_number=number,
                bucket=bucket,
                object_key=key,
                sha256=digest,
                mime_type=PDF_MIME_TYPE,
                size_bytes=len(content),
                processing_status=DocumentProcessingStatus.PENDING,
            )
            session.add(version)
            session.add(
                AuditEvent(
                    actor_id=user_id,
                    action="document.uploaded",
                    entity_type="document_version",
                    entity_id=version_id,
                    request_id=request_id.get(),
                    details={"case_file_id": str(case_id)},
                )
            )
            if submission_id is not None:
                # La vinculación se revierte junto con la versión si falla la transacción.
                session.flush()
                link_version(session, user_id, submission_id, version_id)
    except Exception:
        if attempted:
            # El resultado del COMMIT puede ser incierto. Conciliar antes de borrar.
            logger.error(
                "upload_reconciliation_required", extra={"version_id": str(version_id)}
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
    *,
    submission_id: UUID | None = None,
) -> DocumentVersion:
    document = Document(
        id=uuid4(), case_file_id=case_file_id, document_type=document_type, title=title
    )
    return _upload(
        session, user_id, stream, new_document=document, submission_id=submission_id
    )


def upload_new_version(
    session: Session, user_id: UUID, document_id: UUID, stream: BinaryIO
) -> DocumentVersion:
    return _upload(session, user_id, stream, document_id=document_id)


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


def get_owned_version(
    session: Session, user_id: UUID, version_id: UUID
) -> DocumentVersion:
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

    return version


def read_verified_pdf(
    session: Session, user_id: UUID, version_id: UUID
) -> tuple[DocumentVersion, bytes]:
    """Recupera la versión del propietario y verifica los bytes antes de usarlos."""
    version = get_owned_version(session, user_id, version_id)
    settings = get_settings()

    if version.size_bytes > settings.max_pdf_upload_bytes:
        raise StorageUnavailableError(
            "El archivo supera el límite de descarga configurado."
        )

    content = get_pdf(
        bucket=version.bucket,
        object_key=version.object_key,
        expected_size=version.size_bytes,
    )

    if sha256(content).hexdigest() != version.sha256:
        raise DocumentIntegrityError()

    return version, content


def download_version(
    session: Session,
    user_id: UUID,
    version_id: UUID,
) -> tuple[bytes, str]:
    version, content = read_verified_pdf(session, user_id, version_id)
    filename = f"{version.document_id}-v{version.version_number}.pdf"
    return content, filename
