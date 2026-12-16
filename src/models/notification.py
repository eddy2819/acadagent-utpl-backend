from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_notifications_idempotency_key_1"),
        Index("ix_notifications_status_2", "status", "scheduled_at"),
        CheckConstraint(
            "status IN ('pending','sending','sent','failed','cancelled')",
            name="ck_notifications_status_3",
        ),
        CheckConstraint(
            "(status = 'sent') = (sent_at IS NOT NULL)", name="ck_notifications__4"
        ),
        CheckConstraint(
            "recipient_email !~ '[[:cntrl:]]'",
            name="ck_notifications_recipient_email_5",
        ),
        CheckConstraint(
            "recipient_email ~ '[^[:space:]]'",
            name="ck_notifications_recipient_email_6",
        ),
        CheckConstraint(
            "event_type ~ '[^[:space:]]'", name="ck_notifications_event_type_7"
        ),
        CheckConstraint(
            "idempotency_key ~ '[^[:space:]]'",
            name="ck_notifications_idempotency_key_8",
        ),
        CheckConstraint("status ~ '[^[:space:]]'", name="ck_notifications_status_9"),
        Index("ix_notifications_case_file_id_10", "case_file_id"),
        Index("ix_notifications_submission_id_11", "submission_id"),
        Index("ix_notifications_review_id_12", "review_id"),
        Index("ix_notifications_resolution_id_13", "resolution_id"),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    case_file_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("case_files.id", ondelete="RESTRICT")
    )
    submission_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("submissions.id", ondelete="RESTRICT")
    )
    review_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("human_reviews.id", ondelete="RESTRICT")
    )
    recipient_email: Mapped[str] = mapped_column(Text)
    event_type: Mapped[str] = mapped_column(Text)
    idempotency_key: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolution_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tic_resolutions.id", ondelete="RESTRICT")
    )
