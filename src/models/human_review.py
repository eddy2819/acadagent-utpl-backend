from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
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


class HumanReview(Base):
    __tablename__ = "human_reviews"
    __table_args__ = (
        Index("ix_human_reviews_report_id_1", "report_id", "reviewed_at"),
        CheckConstraint(
            "previous_review_id IS NULL OR previous_review_id <> id",
            name="ck_human_reviews_previous_review_id_2",
        ),
        ForeignKeyConstraint(
            ["report_id", "execution_id"],
            ["reports.id", "reports.execution_id"],
            ondelete="RESTRICT",
            name="fk_human_reviews_report_id_3",
        ),
        ForeignKeyConstraint(
            ["evaluation_id", "execution_id"],
            ["tic_evaluations.id", "tic_evaluations.execution_id"],
            ondelete="RESTRICT",
            name="fk_human_reviews_evaluation_id_4",
        ),
        CheckConstraint("stage ~ '[^[:space:]]'", name="ck_human_reviews_stage_5"),
        CheckConstraint("result ~ '[^[:space:]]'", name="ck_human_reviews_result_6"),
        CheckConstraint(
            "observations ~ '[^[:space:]]'", name="ck_human_reviews_observations_7"
        ),
        Index("ix_human_reviews_assignment_id_8", "assignment_id"),
        Index("ix_human_reviews_previous_review_id_9", "previous_review_id"),
        Index("ix_human_reviews_evaluation_id_10", "evaluation_id"),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    report_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    assignment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("case_file_assignments.id", ondelete="RESTRICT")
    )
    previous_review_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("human_reviews.id", ondelete="RESTRICT")
    )
    stage: Mapped[str] = mapped_column(Text)
    result: Mapped[str] = mapped_column(Text)
    observations: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    evaluation_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tic_evaluations.id", ondelete="RESTRICT")
    )
    execution_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
