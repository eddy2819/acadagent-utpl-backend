from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, Integer, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class RetentionPolicy(Base):
    __tablename__ = "retention_policies"
    __table_args__ = (
        UniqueConstraint(
            "category", "purpose", "version", name="uq_retention_policies_category_1"
        ),
        CheckConstraint(
            "category ~ '[^[:space:]]'", name="ck_retention_policies_category_2"
        ),
        CheckConstraint("version > 0", name="ck_retention_policies_version_3"),
        CheckConstraint(
            "purpose ~ '[^[:space:]]'", name="ck_retention_policies_purpose_4"
        ),
        CheckConstraint(
            "start_event ~ '[^[:space:]]'", name="ck_retention_policies_start_event_5"
        ),
        CheckConstraint(
            "retention_days >= 0", name="ck_retention_policies_retention_days_6"
        ),
        CheckConstraint(
            "action ~ '[^[:space:]]'", name="ck_retention_policies_action_7"
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    category: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer)
    purpose: Mapped[str] = mapped_column(Text)
    start_event: Mapped[str] = mapped_column(Text)
    retention_days: Mapped[int | None] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(Text)
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
