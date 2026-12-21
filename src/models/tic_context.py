from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class TicContext(Base):
    __tablename__ = "tic_contexts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["submission_id", "case_file_id"],
            ["submissions.id", "submissions.case_file_id"],
            ondelete="RESTRICT",
            name="fk_tic_context_submission_case",
        ),
        ForeignKeyConstraint(
            ["case_file_id", "student_id", "study_plan_id", "process_type"],
            [
                "case_files.id",
                "case_files.applicant_id",
                "case_files.target_study_plan_id",
                "case_files.process_type",
            ],
            ondelete="RESTRICT",
            name="fk_tic_context_student_case",
        ),
        ForeignKeyConstraint(
            ["profile_id", "student_id", "tic_call_id", "study_plan_id"],
            [
                "tic_academic_profiles.id",
                "tic_academic_profiles.student_id",
                "tic_academic_profiles.tic_call_id",
                "tic_academic_profiles.study_plan_id",
            ],
            ondelete="RESTRICT",
            name="fk_tic_context_profile_owner",
        ),
        CheckConstraint(
            "process_type = 'proposal_validation'", name="ck_tic_context_process"
        ),
        CheckConstraint(
            "(profile_id IS NULL) = profile_missing", name="ck_tic_contexts__1"
        ),
        CheckConstraint(
            "NOT profile_missing OR academic_summary IS NULL",
            name="ck_tic_contexts_NOT_2",
        ),
        CheckConstraint(
            "stage IN ('summary','extended')", name="ck_tic_contexts_stage_3"
        ),
        UniqueConstraint(
            "submission_id",
            "case_file_id",
            "tic_call_id",
            "stage",
            name="uq_tic_contexts_submission_id_4",
        ),
        CheckConstraint(
            "jsonb_typeof(academic_summary) = 'object'",
            name="ck_tic_contexts_jsonb_typeof_5",
        ),
        CheckConstraint("stage ~ '[^[:space:]]'", name="ck_tic_contexts_stage_6"),
        Index("ix_tic_contexts_case_file_id_7", "case_file_id"),
        Index("ix_tic_contexts_tic_call_id_8", "tic_call_id"),
        Index("ix_tic_contexts_profile_id_9", "profile_id"),
    )
    submission_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
    )
    case_file_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
    )
    tic_call_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tic_calls.id", ondelete="RESTRICT")
    )
    profile_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
    )
    academic_summary: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    academic_snapshot: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    academic_confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    profile_missing: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    stage: Mapped[str] = mapped_column(Text)

    # El servicio deriva estos datos del expediente, nunca del cuerpo público.
    student_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    study_plan_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    process_type: Mapped[str] = mapped_column(
        Text, server_default="proposal_validation"
    )
