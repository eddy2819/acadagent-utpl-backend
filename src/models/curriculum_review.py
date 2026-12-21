from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    false,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class CurriculumReview(Base):
    __tablename__ = "curriculum_reviews"

    __table_args__ = (
        UniqueConstraint(
            "study_plan_id",
            "revision_number",
            name="uq_curriculum_review_revision",
        ),

        CheckConstraint(
            "status IN ('reference', 'verified', 'rejected')",
            name="ck_curriculum_review_status",
        ),

        CheckConstraint(
            "revision_number > 0",
            name="ck_curriculum_review_revision",
        ),

        CheckConstraint(
            "content_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_curriculum_review_hash",
        ),

        CheckConstraint(
            "status <> 'verified' OR academic_source_id IS NOT NULL",
            name="ck_curriculum_verified_source",
        ),

        CheckConstraint(
            "status <> 'rejected' OR NOT available_for_reference",
            name="ck_curriculum_rejected_reference",
        ),

        CheckConstraint(
            "jsonb_typeof(curriculum_snapshot) = 'object'",
            name="ck_curriculum_review_snapshot",
        ),

        Index(
            "ix_curriculum_reviews_plan_date",
            "study_plan_id",
            "reviewed_at",
        ),

        Index(
            "ix_curriculum_reviews_source",
            "academic_source_id",
        ),

        Index(
            "ix_curriculum_reviews_reviewer",
            "reviewed_by",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4,
    )

    study_plan_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "study_plans.id",
            ondelete="RESTRICT",
        ),
    )

    academic_source_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "academic_sources.id",
            ondelete="RESTRICT",
        ),
    )

    status: Mapped[str] = mapped_column(
        String(30)
    )

    available_for_reference: Mapped[bool] = mapped_column(
        Boolean,
        server_default=false(),
    )

    content_sha256: Mapped[str] = mapped_column(
        String(64)
    )

    curriculum_snapshot: Mapped[dict] = mapped_column(
        JSONB
    )

    reviewed_by: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "users.id",
            ondelete="RESTRICT",
        ),
    )

    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    observations: Mapped[str | None] = mapped_column(
        Text
    )

    revision_number: Mapped[int] = mapped_column(
        Integer
    )
