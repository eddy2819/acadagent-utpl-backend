from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class RetentionAction(Base):
    __tablename__ = "retention_actions"
    __table_args__ = (
        UniqueConstraint(
            "policy_id", "batch_id", "storage", name="uq_retention_actions_policy_id_1"
        ),
        Index("ix_retention_actions_status_2", "status", "scheduled_at"),
        CheckConstraint(
            "status IN ('scheduled','held','executed','failed')",
            name="ck_retention_actions_status_3",
        ),
        CheckConstraint(
            "status <> 'held' OR (hold_reason IS NOT NULL AND review_at IS NOT NULL)",
            name="ck_retention_actions_status_4",
        ),
        CheckConstraint(
            "status <> 'executed' OR (executed_at IS NOT NULL AND affected_count IS NOT NULL)",
            name="ck_retention_actions_status_5",
        ),
        CheckConstraint(
            "storage ~ '[^[:space:]]'", name="ck_retention_actions_storage_6"
        ),
        CheckConstraint(
            "status ~ '[^[:space:]]'", name="ck_retention_actions_status_7"
        ),
        CheckConstraint(
            "hold_reason ~ '[^[:space:]]'", name="ck_retention_actions_hold_reason_8"
        ),
        CheckConstraint(
            "affected_count >= 0", name="ck_retention_actions_affected_count_9"
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    policy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("retention_policies.id", ondelete="RESTRICT")
    )
    batch_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    storage: Mapped[str] = mapped_column(Text)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(Text)
    hold_reason: Mapped[str | None] = mapped_column(Text)
    review_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    affected_count: Mapped[int | None] = mapped_column(Integer)
