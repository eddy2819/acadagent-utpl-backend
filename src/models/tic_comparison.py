from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class TicComparison(Base):
    __tablename__ = "tic_comparisons"
    __table_args__ = (
        CheckConstraint("result ~ '[^[:space:]]'", name="ck_tic_comparisons_result_2"),
        CheckConstraint(
            "rationale ~ '[^[:space:]]'", name="ck_tic_comparisons_rationale_3"
        ),
    )
    execution_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("executions.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    result: Mapped[str] = mapped_column(Text)
    rationale: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
