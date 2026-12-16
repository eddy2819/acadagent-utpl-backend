from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class VerifiedCitation(Base):
    __tablename__ = "verified_citations"
    __table_args__ = (
        UniqueConstraint(
            "sent_context_id",
            "claim_key",
            name="uq_verified_citations_sent_context_id_1",
        ),
        ForeignKeyConstraint(
            ["sent_context_id", "fragment_id"],
            ["sent_contexts.id", "sent_contexts.fragment_id"],
            ondelete="RESTRICT",
            name="fk_verified_citations_sent_context_id_2",
        ),
        ForeignKeyConstraint(
            ["evidence_id", "fragment_id"],
            ["tic_evidence.id", "tic_evidence.fragment_id"],
            ondelete="RESTRICT",
            name="fk_verified_citations_evidence_id_3",
        ),
        CheckConstraint(
            "claim_key ~ '[^[:space:]]'", name="ck_verified_citations_claim_key_4"
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    sent_context_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    claim_key: Mapped[str] = mapped_column(Text)
    verified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    evidence_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    fragment_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
