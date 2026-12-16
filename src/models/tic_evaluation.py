from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class TicEvaluation(Base):
    __tablename__ = "tic_evaluations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["execution_id", "proposal_version_id"],
            [
                "proposal_selections.execution_id",
                "proposal_selections.proposal_version_id",
            ],
            ondelete="RESTRICT",
            name="fk_tic_evaluations_execution_id_1",
        ),
        ForeignKeyConstraint(
            ["execution_id", "rubric_version_id"],
            ["executions.id", "executions.rubric_version_id"],
            ondelete="RESTRICT",
            name="fk_tic_evaluations_execution_id_2",
        ),
        UniqueConstraint(
            "execution_id",
            "proposal_version_id",
            name="uq_tic_evaluations_execution_id_3",
        ),
        UniqueConstraint("id", "rubric_version_id", name="uq_tic_evaluations_id_4"),
        UniqueConstraint("id", "execution_id", name="uq_tic_evaluations_id_5"),
        CheckConstraint(
            "student_affinity BETWEEN 1 AND 5",
            name="ck_tic_evaluations_student_affinity_6",
        ),
        CheckConstraint(
            "(affinity_source = 'no_data') = (student_affinity IS NULL)",
            name="ck_tic_evaluations__7",
        ),
        CheckConstraint(
            "completeness IN ('pending','complete')",
            name="ck_tic_evaluations_completeness_8",
        ),
        CheckConstraint(
            "completeness = 'complete' OR rubric_score IS NULL",
            name="ck_tic_evaluations_completeness_9",
        ),
        CheckConstraint(
            "affinity_source IN ('no_data','profile','academic_record','mixed')",
            name="ck_tic_evaluations_affinity_source_10",
        ),
        CheckConstraint(
            "affinity_source ~ '[^[:space:]]'",
            name="ck_tic_evaluations_affinity_source_11",
        ),
        CheckConstraint(
            "student_affinity > 0", name="ck_tic_evaluations_student_affinity_12"
        ),
        CheckConstraint(
            "traffic_light ~ '[^[:space:]]'", name="ck_tic_evaluations_traffic_light_13"
        ),
        CheckConstraint(
            "proposed_result ~ '[^[:space:]]'",
            name="ck_tic_evaluations_proposed_result_14",
        ),
        CheckConstraint(
            "limitations ~ '[^[:space:]]'", name="ck_tic_evaluations_limitations_15"
        ),
        CheckConstraint(
            "rubric_score::text NOT IN ('NaN','Infinity','-Infinity')",
            name="ck_tic_evaluations_rubric_score_16",
        ),
        CheckConstraint(
            "completeness ~ '[^[:space:]]'", name="ck_tic_evaluations_completeness_17"
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    execution_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    proposal_version_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    rubric_version_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    affinity_source: Mapped[str] = mapped_column(Text)
    student_affinity: Mapped[int | None] = mapped_column(Integer)
    traffic_light: Mapped[str | None] = mapped_column(Text)
    proposed_result: Mapped[str | None] = mapped_column(Text)
    limitations: Mapped[str | None] = mapped_column(Text)
    rubric_score: Mapped[Decimal | None] = mapped_column(Numeric)
    completeness: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
