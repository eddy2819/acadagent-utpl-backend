from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from src.enums import DocumentImportStatus
from src.models.academic_base import Timestamps, enum_type


class DocumentImport(Timestamps, Base):
    """Sesión privada. El expediente solo se vincula al confirmar."""

    __tablename__ = "document_imports"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_import_identity"),
        ForeignKeyConstraint(
            ["submission_id", "case_file_id"],
            ["submissions.id", "submissions.case_file_id"],
            name="fk_import_submission",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["case_file_id", "user_id", "process_type"],
            ["case_files.id", "case_files.applicant_id", "case_files.process_type"],
            name="fk_import_case_owner",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "process_type IN ('proposal_validation','course_equivalency')",
            name="ck_import_process",
        ),
        CheckConstraint("expires_at>created_at", name="ck_import_expiry"),
        CheckConstraint(
            "(status='confirmed' AND confirmed_at IS NOT NULL AND confirmed_at>=created_at AND confirmed_at<expires_at AND submission_id IS NOT NULL AND case_file_id IS NOT NULL) OR (status<>'confirmed' AND confirmed_at IS NULL AND submission_id IS NULL AND case_file_id IS NULL)",
            name="ck_import_confirmation",
        ),
        CheckConstraint(
            "(status='failed')=(error_code IS NOT NULL)", name="ck_import_failure"
        ),
        CheckConstraint(
            "error_code IS NULL OR error_code ~ '^[A-Za-z0-9_]+$'",
            name="ck_import_error_code",
        ),
        Index("ix_import_owner_status", "user_id", "status"),
        Index("ix_import_expiry", "status", "expires_at"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    process_type: Mapped[str]
    status: Mapped[DocumentImportStatus] = mapped_column(
        enum_type(DocumentImportStatus, "ck_import_status"), server_default="created"
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    case_file_id: Mapped[UUID | None]
    submission_id: Mapped[UUID | None] = mapped_column(index=True)
    error_code: Mapped[str | None] = mapped_column(String(64))
