from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKeyConstraint,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class ProposalSelection(Base):
    __tablename__ = "proposal_selections"
    __table_args__ = (
        ForeignKeyConstraint(
            ["execution_id", "submission_id", "stage"],
            ["executions.id", "executions.submission_id", "executions.stage"],
            ondelete="RESTRICT",
            name="fk_proposal_selections_execution_id_1",
        ),
        ForeignKeyConstraint(
            ["proposal_version_id", "submission_id", "stage"],
            [
                "tic_proposal_versions.id",
                "tic_proposal_versions.submission_id",
                "tic_proposal_versions.stage",
            ],
            ondelete="RESTRICT",
            name="fk_proposal_selections_proposal_version_i_2",
        ),
        UniqueConstraint(
            "execution_id", "position", name="uq_proposal_selections_execution_id_3"
        ),
        CheckConstraint(
            "stage IN ('summary','extended')", name="ck_proposal_selections_stage_4"
        ),
        CheckConstraint(
            "process_type = 'proposal_validation'",
            name="ck_proposal_selections_process_type_5",
        ),
        ForeignKeyConstraint(
            ["execution_id", "process_type"],
            ["executions.id", "executions.process_type"],
            ondelete="RESTRICT",
            name="fk_proposal_selections_execution_id_6",
        ),
        CheckConstraint(
            "stage ~ '[^[:space:]]'", name="ck_proposal_selections_stage_7"
        ),
        CheckConstraint("position > 0", name="ck_proposal_selections_position_8"),
        CheckConstraint(
            "process_type IN ('course_equivalency','proposal_validation')",
            name="ck_proposal_selections_process_type_9",
        ),
    )
    execution_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    proposal_version_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True
    )
    submission_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    stage: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer)
    process_type: Mapped[str] = mapped_column(Text)
