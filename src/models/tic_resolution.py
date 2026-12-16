from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class TicResolution(Base):
    __tablename__ = "tic_resolutions"
    __table_args__ = (
        UniqueConstraint("id", "evaluation_id", name="uq_tic_resolutions_id_1"),
        ForeignKeyConstraint(
            ["previous_id", "evaluation_id"],
            ["tic_resolutions.id", "tic_resolutions.evaluation_id"],
            ondelete="RESTRICT",
            name="fk_tic_resolutions_previous_id_2",
        ),
        CheckConstraint(
            "previous_id IS NULL OR previous_id <> id",
            name="ck_tic_resolutions_previous_id_3",
        ),
        CheckConstraint(
            "scope IN ('internal','final')", name="ck_tic_resolutions_scope_4"
        ),
        CheckConstraint(
            "(origin = 'human' AND review_id IS NOT NULL AND objective_rule_id IS NULL) OR (origin = 'automatic' AND result = 'rejected' AND scope = 'internal' AND review_id IS NULL AND objective_rule_id IS NOT NULL AND verification IS NOT NULL)",
            name="ck_tic_resolutions__5",
        ),
        UniqueConstraint(
            "review_id", "evaluation_id", name="uq_tic_resolutions_review_id_6"
        ),
        Index(
            "uq_tic_resolutions_evaluation_id_7",
            "evaluation_id",
            unique=True,
            postgresql_where=text("origin = 'automatic'"),
        ),
        UniqueConstraint("previous_id", name="uq_tic_resolutions_previous_id_8"),
        CheckConstraint("origin ~ '[^[:space:]]'", name="ck_tic_resolutions_origin_9"),
        CheckConstraint("scope ~ '[^[:space:]]'", name="ck_tic_resolutions_scope_10"),
        CheckConstraint(
            "jsonb_typeof(verification) = 'object'",
            name="ck_tic_resolutions_jsonb_typeof_11",
        ),
        CheckConstraint("result ~ '[^[:space:]]'", name="ck_tic_resolutions_result_12"),
        CheckConstraint("reason ~ '[^[:space:]]'", name="ck_tic_resolutions_reason_13"),
        Index("ix_tic_resolutions_evaluation_id_14", "evaluation_id"),
        Index("ix_tic_resolutions_objective_rule_id_15", "objective_rule_id"),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    evaluation_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tic_evaluations.id", ondelete="RESTRICT")
    )
    origin: Mapped[str] = mapped_column(Text)
    scope: Mapped[str] = mapped_column(Text)
    review_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("human_reviews.id", ondelete="RESTRICT")
    )
    objective_rule_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tic_objective_rules.id", ondelete="RESTRICT")
    )
    verification: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    previous_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    result: Mapped[str] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(Text)
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
