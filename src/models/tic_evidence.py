from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class TicEvidence(Base):
    __tablename__ = "tic_evidence"
    __table_args__ = (
        ForeignKeyConstraint(
            ["evaluation_id", "criterion_id"],
            ["tic_scores.evaluation_id", "tic_scores.criterion_id"],
            ondelete="RESTRICT",
            name="fk_tic_evidence_evaluation_id_1",
        ),
        CheckConstraint(
            "(fragment_id IS NOT NULL AND field_path IS NULL AND value_hash IS NULL) OR (fragment_id IS NULL AND field_path LIKE '/%' AND field_path IS NOT NULL AND value_hash IS NOT NULL AND source_id IS NULL)",
            name="ck_tic_evidence__2",
        ),
        UniqueConstraint("id", "fragment_id", name="uq_tic_evidence_id_3"),
        CheckConstraint("purpose ~ '[^[:space:]]'", name="ck_tic_evidence_purpose_4"),
        CheckConstraint(
            "field_path ~ '[^[:space:]]'", name="ck_tic_evidence_field_path_5"
        ),
        CheckConstraint(
            "value_hash ~ '^[0-9a-f]{64}$'", name="ck_tic_evidence_value_hash_6"
        ),
        Index("ix_tic_evidence_evaluation_id_7", "evaluation_id"),
        Index("ix_tic_evidence_source_id_8", "source_id"),
        Index("ix_tic_evidence_fragment_id_9", "fragment_id"),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    evaluation_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tic_evaluations.id", ondelete="RESTRICT")
    )
    criterion_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    purpose: Mapped[str] = mapped_column(Text)
    source_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("academic_sources.id", ondelete="RESTRICT")
    )
    fragment_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("source_fragments.id", ondelete="RESTRICT")
    )
    field_path: Mapped[str | None] = mapped_column(Text)
    value_hash: Mapped[str | None] = mapped_column(Text)
