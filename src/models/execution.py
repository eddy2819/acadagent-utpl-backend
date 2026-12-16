from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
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
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class Execution(Base):
    __tablename__ = "executions"
    __table_args__ = (
        UniqueConstraint("thread_id", name="uq_executions_thread_id_1"),
        UniqueConstraint("idempotency_key", name="uq_executions_idempotency_key_2"),
        Index("ix_executions_submission_id_3", "submission_id", "status"),
        CheckConstraint(
            "previous_execution_id IS NULL OR previous_execution_id <> id",
            name="ck_executions_previous_execution_4",
        ),
        CheckConstraint(
            "finished_at IS NULL OR finished_at >= created_at",
            name="ck_executions_finished_at_5",
        ),
        ForeignKeyConstraint(
            ["rule_version_id", "process_type"],
            ["rule_versions.id", "rule_versions.process_type"],
            ondelete="RESTRICT",
            name="fk_executions_rule_version_id_6",
        ),
        ForeignKeyConstraint(
            ["rubric_version_id", "stage", "process_type"],
            [
                "rubric_versions.id",
                "rubric_versions.stage",
                "rubric_versions.process_type",
            ],
            ondelete="RESTRICT",
            name="fk_executions_rubric_version_id_7",
        ),
        UniqueConstraint("id", "submission_id", "stage", name="uq_executions_id_8"),
        UniqueConstraint("id", "rubric_version_id", name="uq_executions_id_9"),
        CheckConstraint(
            "process_type <> 'proposal_validation' OR (rubric_version_id IS NOT NULL AND stage IN ('summary','extended'))",
            name="ck_executions_process_type_10",
        ),
        UniqueConstraint("id", "process_type", name="uq_executions_id_11"),
        CheckConstraint(
            "status IN ('pending','running','waiting','succeeded','failed','cancelled')",
            name="ck_executions_status_12",
        ),
        CheckConstraint(
            "thread_id ~ '[^[:space:]]'", name="ck_executions_thread_id_13"
        ),
        CheckConstraint(
            "idempotency_key ~ '[^[:space:]]'", name="ck_executions_idempotency_key_14"
        ),
        CheckConstraint("status ~ '[^[:space:]]'", name="ck_executions_status_15"),
        CheckConstraint(
            "workflow_version ~ '[^[:space:]]'",
            name="ck_executions_workflow_version_16",
        ),
        CheckConstraint("stage ~ '[^[:space:]]'", name="ck_executions_stage_17"),
        CheckConstraint(
            "process_type IN ('course_equivalency','proposal_validation')",
            name="ck_executions_process_type_18",
        ),
        Index("ix_executions_rule_version_id_19", "rule_version_id"),
        Index("ix_executions_previous_execution_20", "previous_execution_id"),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    submission_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("submissions.id", ondelete="RESTRICT")
    )
    rule_version_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("rule_versions.id", ondelete="RESTRICT")
    )
    previous_execution_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("executions.id", ondelete="RESTRICT")
    )
    thread_id: Mapped[str] = mapped_column(Text)
    idempotency_key: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    workflow_version: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    stage: Mapped[str] = mapped_column(Text)
    process_type: Mapped[str] = mapped_column(Text)
    rubric_version_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
