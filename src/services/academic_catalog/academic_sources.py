from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.academic_source import AcademicSource
from src.models.document import Document
from src.models.document_version import DocumentVersion

from src.schemas.curriculum_verification import (
    AcademicSourceCreate,
)
from src.services.proposal_validation.common import (
    audit,
    invalid,
    missing,
)


class AcademicSourceService:
    def __init__(self, db: Session):
        self.db = db

    def get(
        self,
        source_id: UUID,
    ) -> AcademicSource:
        source = self.db.get(
            AcademicSource,
            source_id,
        )

        if source is None:
            raise missing()

        return source

    def require_valid(
        self,
        source_id: UUID,
        *,
        at: datetime | None = None,
    ) -> AcademicSource:
        source = self.get(source_id)

        now = at or datetime.now(UTC)

        if source.authorized_at > now:
            raise invalid(
                "La fuente académica todavía no está autorizada."
            )

        if (
            source.valid_until is not None
            and source.valid_until <= now
        ):
            raise invalid(
                "La fuente académica ha expirado."
            )

        return source

    def create(
        self,
        actor_id: UUID,
        data: AcademicSourceCreate,
    ) -> AcademicSource:
        now = datetime.now(UTC)

        if (
            data.valid_until is not None
            and data.valid_until <= now
        ):
            raise invalid(
                "La vigencia debe ser posterior "
                "a la fecha actual."
            )

        if data.document_version_id is not None:
            self._validate_document(
                data.document_version_id
            )

        source = AcademicSource(
            origin=data.origin,
            institutional_reference=(
                data.institutional_reference
            ),
            document_version_id=data.document_version_id,
            authorized_at=now,
            valid_until=data.valid_until,
        )

        self.db.add(source)
        self.db.flush()

        audit(
            self.db,
            actor_id,
            source,
            "academic_source.created",
        )

        return source

    def _validate_document(
        self,
        document_version_id: UUID,
    ) -> None:
        statement = (
            select(DocumentVersion.id)
            .join(
                Document,
                Document.id == DocumentVersion.document_id,
            )
            .where(
                DocumentVersion.id == document_version_id,
                Document.case_file_id.is_(None),
            )
        )

        document_id = self.db.scalar(statement)

        if document_id is None:
            raise invalid(
                "Se requiere una versión documental "
                "institucional independiente de expedientes."
            )
