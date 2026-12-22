from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class SyllabusDraft(Base):
    __tablename__ = "syllabus_drafts"

    __table_args__ = (
        UniqueConstraint(
            "study_plan_course_id",
            "document_version_id",
            name="uq_syllabus_draft_course_document",
        ),

        CheckConstraint(
            "status IN ("
            "'pending_review',"
            "'corrected',"
            "'approved',"
            "'rejected'"
            ")",
            name="ck_syllabus_draft_status",
        ),

        CheckConstraint(
            "revision >= 1",
            name="ck_syllabus_draft_revision",
        ),

        CheckConstraint(
            "jsonb_typeof(facts) = 'array'",
            name="ck_syllabus_draft_facts",
        ),

        CheckConstraint(
            "jsonb_typeof(extraction_metadata) = 'object'",
            name="ck_syllabus_draft_metadata",
        ),

        CheckConstraint(
            "(status = 'approved') = "
            "(target_syllabus_id IS NOT NULL)",
            name="ck_syllabus_draft_publication",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    study_plan_course_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "study_plan_courses.id",
            ondelete="RESTRICT",
        ),
        index=True,
    )

    academic_source_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "academic_sources.id",
            ondelete="RESTRICT",
        ),
    )

    document_version_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "document_versions.id",
            ondelete="RESTRICT",
        ),
    )

    document_sha256: Mapped[str] = mapped_column(
        String(64)
    )

    status: Mapped[str] = mapped_column(
        Text,
        default="pending_review",
        index=True,
    )

    revision: Mapped[int] = mapped_column(
        Integer,
        default=1,
    )

    facts: Mapped[list] = mapped_column(
        JSONB
    )

    extraction_metadata: Mapped[dict] = mapped_column(
        JSONB
    )

    created_by: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "users.id",
            ondelete="RESTRICT",
        ),
    )

    reviewed_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "users.id",
            ondelete="RESTRICT",
        ),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    target_syllabus_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "target_syllabi.id",
            ondelete="RESTRICT",
        ),
        unique=True,
    )
