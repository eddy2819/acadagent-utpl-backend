"""Institutional syllabus storage and source registration."""

import logging

from hashlib import sha256
from typing import BinaryIO
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.config import get_settings
from src.core.constants import PDF_MIME_TYPE
from src.core.exceptions import (
    DocumentIntegrityError,
)
from src.core.logging import request_id
from src.db.transactions import write_transaction
from src.enums import DocumentProcessingStatus
from src.integrations.minio_client import (
    get_pdf,
    put_pdf,
)
from src.models.audit_event import AuditEvent
from src.models.document import Document
from src.models.document_version import DocumentVersion
from src.schemas.curriculum_verification import (
    AcademicSourceCreate,
)
from src.schemas.syllabus_workflow import (
    InstitutionalUploadRead,
)
from src.services.academic_catalog.academic_sources import (
    AcademicSourceService,
)
from src.services.ai.common import lock_resource
from src.services.proposal_validation.common import (
    TicError,
    invalid,
)
from src.tools.validate_document import (
    read_and_validate_pdf,
)


logger = logging.getLogger(__name__)


class InstitutionalUploadService:
    DOCUMENT_TYPE = "institutional_syllabus"

    def __init__(
        self,
        db: Session,
    ):
        self.db = db

        self.settings = get_settings()

    def upload(
        self,
        *,
        actor_id: UUID,
        stream: BinaryIO,
        title: str,
        institutional_reference: str,
        document_id: UUID | None = None,
    ) -> InstitutionalUploadRead:
        title = title.strip()

        institutional_reference = (
            institutional_reference.strip()
        )

        if not 3 <= len(title) <= 300:
            raise invalid(
                "Título institucional inválido."
            )

        if not 5 <= len(institutional_reference) <= 2000:
            raise invalid(
                "Referencia institucional inválida."
            )

        content = read_and_validate_pdf(
            stream=stream,
            max_bytes=self.settings.max_pdf_upload_bytes,
            max_pages=self.settings.max_pdf_pages,
        )

        digest = sha256(content).hexdigest()

        version_id = uuid4()

        destination_id = (
            document_id or uuid4()
        )

        key = (
            f"institutional/syllabi/{destination_id}/"
            f"versions/{version_id}.pdf"
        )

        attempted = False

        try:
            with write_transaction(self.db):
                lock_resource(
                    self.db,
                    f"institutional-syllabus:{digest}",
                )

                duplicate = self.db.scalar(
                    select(DocumentVersion.id)
                    .join(
                        Document,
                        Document.id
                        == DocumentVersion.document_id,
                    )
                    .where(
                        DocumentVersion.sha256 == digest,
                        Document.case_file_id.is_(None),
                        Document.document_type
                        == self.DOCUMENT_TYPE,
                    )
                    .limit(1)
                )

                if duplicate is not None:
                    raise TicError(
                        "institutional_pdf_duplicate",
                        "El PDF institucional ya existe.",
                    )

                if document_id is None:
                    document = Document(
                        id=destination_id,
                        case_file_id=None,
                        document_type=self.DOCUMENT_TYPE,
                        title=title,
                    )

                    self.db.add(document)

                    self.db.flush()

                    version_number = 1

                else:
                    document = self.db.scalar(
                        select(Document)
                        .where(
                            Document.id == document_id,
                            Document.case_file_id.is_(None),
                            Document.document_type
                            == self.DOCUMENT_TYPE,
                        )
                        .with_for_update()
                    )

                    if document is None:
                        raise invalid(
                            "Documento institucional inexistente."
                        )

                    previous = self.db.scalar(
                        select(
                            func.max(
                                DocumentVersion.version_number
                            )
                        )
                        .where(
                            DocumentVersion.document_id
                            == document.id
                        )
                    )

                    version_number = (previous or 0) + 1

                attempted = True

                put_pdf(
                    bucket=self.settings.minio_bucket,
                    object_key=key,
                    content=content,
                )

                stored = get_pdf(
                    bucket=self.settings.minio_bucket,
                    object_key=key,
                    expected_size=len(content),
                )

                if sha256(stored).hexdigest() != digest:
                    raise DocumentIntegrityError()

                version = DocumentVersion(
                    id=version_id,
                    document_id=document.id,
                    uploaded_by=actor_id,
                    version_number=version_number,
                    bucket=self.settings.minio_bucket,
                    object_key=key,
                    sha256=digest,
                    mime_type=PDF_MIME_TYPE,
                    size_bytes=len(content),
                    processing_status=(
                        DocumentProcessingStatus.PENDING
                    ),
                )

                self.db.add(version)

                self.db.flush()

                source = AcademicSourceService(
                    self.db
                ).create(
                    actor_id=actor_id,
                    data=AcademicSourceCreate(
                        origin="institutional_syllabus",
                        institutional_reference=(
                            institutional_reference
                        ),
                        document_version_id=version.id,
                    ),
                )

                self.db.add(
                    AuditEvent(
                        actor_id=actor_id,
                        action="institutional_syllabus.uploaded",
                        entity_type="document_versions",
                        entity_id=version.id,
                        request_id=request_id.get(),
                        details={
                            "sha256": digest,
                            "version": version_number,
                            "source_id": str(source.id),
                        },
                    )
                )

                result = InstitutionalUploadRead(
                    document_id=document.id,
                    document_version_id=version.id,
                    academic_source_id=source.id,
                    version_number=version_number,
                    sha256=digest,
                    size_bytes=len(content),
                )

            return result

        except Exception:
            if attempted:
                logger.error(
                    "institutional_upload_reconciliation_required",
                    extra={
                        "version_id": str(version_id),
                        "object_key": key,
                    },
                )

            raise
