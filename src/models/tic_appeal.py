from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class TicAppeal(Base):
    __tablename__ = "tic_appeals"
    __table_args__ = (
        Index("ix_tic_appeals_resolution_id_1", "resolution_id"),
        CheckConstraint(
            "response_resolution_id IS NULL OR response_review_id IS NOT NULL",
            name="ck_tic_appeals_response_resolutio_2",
        ),
        CheckConstraint("status ~ '[^[:space:]]'", name="ck_tic_appeals_status_3"),
        CheckConstraint("reason ~ '[^[:space:]]'", name="ck_tic_appeals_reason_4"),
        Index("ix_tic_appeals_response_review_id_5", "response_review_id"),
        Index("ix_tic_appeals_response_resolutio_6", "response_resolution_id"),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    resolution_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tic_resolutions.id", ondelete="RESTRICT")
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    status: Mapped[str] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(Text)
    response_review_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("human_reviews.id", ondelete="RESTRICT")
    )
    response_resolution_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tic_resolutions.id", ondelete="RESTRICT")
    )
