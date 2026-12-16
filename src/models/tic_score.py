from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Numeric, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class TicScore(Base):
    __tablename__ = "tic_scores"
    __table_args__ = (
        ForeignKeyConstraint(
            ["evaluation_id", "rubric_version_id"],
            ["tic_evaluations.id", "tic_evaluations.rubric_version_id"],
            ondelete="RESTRICT",
            name="fk_tic_scores_evaluation_id_1",
        ),
        ForeignKeyConstraint(
            ["criterion_id", "rubric_version_id"],
            ["rubric_criteria.id", "rubric_criteria.rubric_version_id"],
            ondelete="RESTRICT",
            name="fk_tic_scores_criterion_id_2",
        ),
        ForeignKeyConstraint(
            ["level_id", "criterion_id"],
            ["rubric_criterion_levels.id", "rubric_criterion_levels.criterion_id"],
            ondelete="RESTRICT",
            name="fk_tic_scores_level_id_3",
        ),
        CheckConstraint(
            "(status = 'pending' AND level_id IS NULL AND contribution IS NULL) OR (status = 'scored' AND level_id IS NOT NULL AND contribution IS NOT NULL)",
            name="ck_tic_scores__4",
        ),
        CheckConstraint("status ~ '[^[:space:]]'", name="ck_tic_scores_status_5"),
        CheckConstraint(
            "contribution::text NOT IN ('NaN','Infinity','-Infinity')",
            name="ck_tic_scores_contribution_6",
        ),
        CheckConstraint("rationale ~ '[^[:space:]]'", name="ck_tic_scores_rationale_7"),
    )
    evaluation_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    criterion_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    rubric_version_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    level_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    status: Mapped[str] = mapped_column(Text)
    contribution: Mapped[Decimal | None] = mapped_column(Numeric)
    rationale: Mapped[str] = mapped_column(Text)
