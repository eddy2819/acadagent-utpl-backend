from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKeyConstraint, Index, func, text
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from src.enums import ProposalDocumentRole
from src.models.academic_base import enum_type


class TicProposalDocument(Base):
    __tablename__ = "tic_proposal_documents"
    __table_args__ = (
        ForeignKeyConstraint(
            ["proposal_version_id", "submission_id"],
            ["tic_proposal_versions.id", "tic_proposal_versions.submission_id"],
            name="fk_proposal_doc_version",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["submission_id", "document_version_id"],
            [
                "submission_documents.submission_id",
                "submission_documents.document_version_id",
            ],
            name="fk_proposal_doc_attachment",
            ondelete="RESTRICT",
        ),
        Index(
            "uq_proposal_main",
            "proposal_version_id",
            unique=True,
            postgresql_where=text("document_role='main'"),
        ),
        Index("ix_proposal_doc_attachment", "submission_id", "document_version_id"),
    )
    proposal_version_id: Mapped[UUID] = mapped_column(primary_key=True)
    document_version_id: Mapped[UUID] = mapped_column(primary_key=True)
    submission_id: Mapped[UUID]
    document_role: Mapped[ProposalDocumentRole] = mapped_column(
        enum_type(ProposalDocumentRole, "ck_proposal_doc_role")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
