from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class TicProposalReference(Base):
    __tablename__ = "tic_proposal_references"
    __table_args__ = (
        UniqueConstraint(
            "version_id", "position", name="uq_tic_proposal_references_version_id_1"
        ),
        CheckConstraint(
            "year BETWEEN 1 AND 9999", name="ck_tic_proposal_references_year_2"
        ),
        CheckConstraint("position > 0", name="ck_tic_proposal_references_position_3"),
        CheckConstraint(
            "citation ~ '[^[:space:]]'", name="ck_tic_proposal_references_citation_4"
        ),
        CheckConstraint("year > 0", name="ck_tic_proposal_references_year_5"),
        CheckConstraint(
            "url_or_doi ~ '[^[:space:]]'",
            name="ck_tic_proposal_references_url_or_doi_6",
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    version_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tic_proposal_versions.id", ondelete="RESTRICT")
    )
    position: Mapped[int] = mapped_column(Integer)
    citation: Mapped[str] = mapped_column(Text)
    year: Mapped[int | None] = mapped_column(Integer)
    url_or_doi: Mapped[str | None] = mapped_column(Text)
