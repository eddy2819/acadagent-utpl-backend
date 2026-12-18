from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class TicProposalVersion(Base):
    __tablename__ = "tic_proposal_versions"
    __table_args__ = (
        UniqueConstraint("id", "submission_id", name="uq_proposal_version_submission"),
        ForeignKeyConstraint(
            ["proposal_id", "case_file_id", "tic_call_id"],
            [
                "tic_proposals.id",
                "tic_proposals.case_file_id",
                "tic_proposals.tic_call_id",
            ],
            ondelete="RESTRICT",
            name="fk_tic_proposal_versions_proposal_id_1",
        ),
        UniqueConstraint(
            "proposal_id",
            "version_number",
            name="uq_tic_proposal_versions_proposal_id_2",
        ),
        UniqueConstraint(
            "submission_id",
            "proposal_id",
            name="uq_tic_proposal_versions_submission_id_3",
        ),
        UniqueConstraint(
            "id", "submission_id", "stage", name="uq_tic_proposal_versions_id_4"
        ),
        CheckConstraint(
            "stage IN ('summary','extended')", name="ck_tic_proposal_versions_stage_5"
        ),
        CheckConstraint(
            "submitted_at IS NULL OR (title IS NOT NULL AND problem_statement IS NOT NULL AND application_context IS NOT NULL AND province IS NOT NULL AND canton IS NOT NULL AND parish IS NOT NULL AND domain_id IS NOT NULL AND general_objective IS NOT NULL)",
            name="ck_tic_proposal_versions_submitted_at_6",
        ),
        CheckConstraint(
            "problem_statement IS NULL OR cardinality(regexp_split_to_array(regexp_replace(problem_statement, '^[[:space:]]+|[[:space:]]+$', '', 'g'), '[[:space:]]+')) <= 300",
            name="ck_tic_proposal_versions_problem_statement_7",
        ),
        ForeignKeyConstraint(
            ["submission_id", "case_file_id", "tic_call_id", "stage"],
            [
                "tic_contexts.submission_id",
                "tic_contexts.case_file_id",
                "tic_contexts.tic_call_id",
                "tic_contexts.stage",
            ],
            ondelete="RESTRICT",
            name="fk_tic_proposal_versions_submission_id_8",
        ),
        CheckConstraint(
            "submitted_at IS NULL OR submitted_at >= created_at",
            name="ck_tic_proposal_versions_submitted_at_9",
        ),
        CheckConstraint(
            "version_number > 0", name="ck_tic_proposal_versions_version_number_10"
        ),
        CheckConstraint(
            "stage ~ '[^[:space:]]'", name="ck_tic_proposal_versions_stage_11"
        ),
        CheckConstraint(
            "title ~ '[^[:space:]]'", name="ck_tic_proposal_versions_title_12"
        ),
        CheckConstraint(
            "problem_statement ~ '[^[:space:]]'",
            name="ck_tic_proposal_versions_problem_statement_13",
        ),
        CheckConstraint(
            "application_context ~ '[^[:space:]]'",
            name="ck_tic_proposal_versions_application_contex_14",
        ),
        CheckConstraint(
            "province ~ '[^[:space:]]'", name="ck_tic_proposal_versions_province_15"
        ),
        CheckConstraint(
            "canton ~ '[^[:space:]]'", name="ck_tic_proposal_versions_canton_16"
        ),
        CheckConstraint(
            "parish ~ '[^[:space:]]'", name="ck_tic_proposal_versions_parish_17"
        ),
        CheckConstraint(
            "general_objective ~ '[^[:space:]]'",
            name="ck_tic_proposal_versions_general_objective_18",
        ),
        CheckConstraint(
            "work_description ~ '[^[:space:]]'",
            name="ck_tic_proposal_versions_work_description_19",
        ),
        CheckConstraint(
            "general_justification ~ '[^[:space:]]'",
            name="ck_tic_proposal_versions_general_justificat_20",
        ),
        CheckConstraint(
            "technical_justification ~ '[^[:space:]]'",
            name="ck_tic_proposal_versions_technical_justific_21",
        ),
        CheckConstraint(
            "research_justification ~ '[^[:space:]]'",
            name="ck_tic_proposal_versions_research_justifica_22",
        ),
        CheckConstraint(
            "innovation_justification ~ '[^[:space:]]'",
            name="ck_tic_proposal_versions_innovation_justifi_23",
        ),
        Index("ix_tic_proposal_versions_domain_id_24", "domain_id"),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    proposal_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    case_file_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    tic_call_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    submission_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    version_number: Mapped[int] = mapped_column(Integer)
    stage: Mapped[str] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(Text)
    problem_statement: Mapped[str | None] = mapped_column(Text)
    application_context: Mapped[str | None] = mapped_column(Text)
    province: Mapped[str | None] = mapped_column(Text)
    canton: Mapped[str | None] = mapped_column(Text)
    parish: Mapped[str | None] = mapped_column(Text)
    domain_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("academic_domains.id", ondelete="RESTRICT")
    )
    general_objective: Mapped[str | None] = mapped_column(Text)
    work_description: Mapped[str | None] = mapped_column(Text)
    general_justification: Mapped[str | None] = mapped_column(Text)
    technical_justification: Mapped[str | None] = mapped_column(Text)
    research_justification: Mapped[str | None] = mapped_column(Text)
    innovation_justification: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
