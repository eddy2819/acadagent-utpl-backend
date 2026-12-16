from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class NotificationAttempt(Base):
    __tablename__ = "notification_attempts"
    __table_args__ = (
        UniqueConstraint(
            "notification_id",
            "attempt_number",
            name="uq_notification_attempts_notification_id_1",
        ),
        CheckConstraint(
            "attempt_number > 0", name="ck_notification_attempts_attempt_number_2"
        ),
        CheckConstraint(
            "result ~ '[^[:space:]]'", name="ck_notification_attempts_result_3"
        ),
        CheckConstraint(
            "provider_reference ~ '[^[:space:]]'",
            name="ck_notification_attempts_provider_reference_4",
        ),
        CheckConstraint(
            "error_code ~ '[^[:space:]]'", name="ck_notification_attempts_error_code_5"
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    notification_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("notifications.id", ondelete="RESTRICT")
    )
    attempt_number: Mapped[int] = mapped_column(Integer)
    result: Mapped[str] = mapped_column(Text)
    provider_reference: Mapped[str | None] = mapped_column(Text)
    error_code: Mapped[str | None] = mapped_column(Text)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
