from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy import (
    Enum as SqlEnum,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from src.enums import SubmissionStatus


class Submission(Base):
    __tablename__ = "submissions"

    __table_args__ = (
        UniqueConstraint("id", "case_file_id", name="uq_submissions_case_identity"),
        UniqueConstraint(
            "case_file_id",
            "submission_number",
            name="uq_submissions_case_file_number",
        ),
        CheckConstraint(
            "submission_number >= 1",
            name="ck_submissions_number_positive",
        ),
        CheckConstraint(
            """
            (
                review_status = 'draft'
                AND submitted_at IS NULL
            )
            OR
            (
                review_status <> 'draft'
                AND submitted_at IS NOT NULL
            )
            """,
            name="ck_submissions_status_submitted_at",
        ),
        Index(
            "ix_submissions_case_file_status",
            "case_file_id",
            "review_status",
        ),
        Index(
            "uq_submissions_one_draft_per_case_file",
            "case_file_id",
            unique=True,
            postgresql_where=text("review_status = 'draft'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    case_file_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("case_files.id", ondelete="RESTRICT"),
        nullable=False,
    )

    submission_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    review_status: Mapped[SubmissionStatus] = mapped_column(
        SqlEnum(
            SubmissionStatus,
            name="ck_submissions_review_status",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda items: [item.value for item in items],
        ),
        default=SubmissionStatus.DRAFT,
        server_default=SubmissionStatus.DRAFT.value,
        nullable=False,
    )

    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
