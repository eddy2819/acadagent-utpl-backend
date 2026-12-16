from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class SubmissionIssue(Base):
    __tablename__ = "submission_issues"

    __table_args__ = (
        ForeignKeyConstraint(
            ["submission_id", "document_version_id"],
            [
                "submission_documents.submission_id",
                "submission_documents.document_version_id",
            ],
            name="fk_submission_issues_submission_document",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "length(trim(code)) > 0",
            name="ck_submission_issues_code_not_blank",
        ),
        CheckConstraint(
            "length(trim(detail)) > 0",
            name="ck_submission_issues_detail_not_blank",
        ),
        CheckConstraint(
            "(resolved_at IS NULL) = (resolution_reason IS NULL)",
            name="ck_submission_issues_resolution",
        ),
        CheckConstraint(
            "resolved_at IS NULL OR resolved_at >= created_at",
            name="ck_submission_issues_resolution_date",
        ),
        CheckConstraint(
            """
            resolution_reason IS NULL
            OR length(trim(resolution_reason)) > 0
            """,
            name="ck_submission_issues_reason_not_blank",
        ),
        Index(
            "ix_submission_issues_submission_resolved",
            "submission_id",
            "resolved_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    submission_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("submissions.id", ondelete="RESTRICT"),
        nullable=False,
    )

    document_version_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
    )

    reported_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    code: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    detail: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    is_blocking: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    resolution_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
