from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class TicProposal(Base):
    __tablename__ = "tic_proposals"
    __table_args__ = (
        UniqueConstraint(
            "id", "case_file_id", "tic_call_id", name="uq_tic_proposals_id_1"
        ),
        Index("ix_tic_proposals_case_file_id_2", "case_file_id", "tic_call_id"),
        Index("ix_tic_proposals_tic_call_id_3", "tic_call_id"),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    case_file_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("case_files.id", ondelete="RESTRICT")
    )
    tic_call_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tic_calls.id", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
