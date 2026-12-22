from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class AIPrivacyReview(Base):
    __tablename__ = "ai_privacy_reviews"
    __table_args__ = (
        UniqueConstraint("policy_id", "fingerprint", name="uq_privacy_content"),
        CheckConstraint(
            "status IN ('blocked','pending','approved','rejected','revoked')",
            name="ck_privacy_state",
        ),
        CheckConstraint(
            "status != 'approved' OR (reviewer_id IS NOT NULL AND decided_at IS NOT NULL AND categories = '[]'::jsonb)",
            name="ck_privacy_approval",
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    policy_id: Mapped[UUID] = mapped_column(ForeignKey("ai_policies.id"))
    fingerprint: Mapped[str]
    detector: Mapped[str]
    version: Mapped[int]
    status: Mapped[str]
    categories: Mapped[list[str]] = mapped_column(JSONB)
    requester_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    reviewer_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    scanned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
