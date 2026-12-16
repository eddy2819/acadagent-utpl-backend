from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class ExecutionStep(Base):
    __tablename__ = "execution_steps"
    __table_args__ = (
        UniqueConstraint(
            "execution_id",
            "node_instance",
            "attempt",
            name="uq_execution_steps_execution_id_1",
        ),
        CheckConstraint(
            "agent IN ('orchestrator','course_equivalency','proposal_validation')",
            name="ck_execution_steps_agent_2",
        ),
        UniqueConstraint("id", "execution_id", "node", name="uq_execution_steps_id_3"),
        CheckConstraint("node ~ '[^[:space:]]'", name="ck_execution_steps_node_4"),
        CheckConstraint(
            "node_instance ~ '[^[:space:]]'", name="ck_execution_steps_node_instance_5"
        ),
        CheckConstraint("agent ~ '[^[:space:]]'", name="ck_execution_steps_agent_6"),
        CheckConstraint("attempt > 0", name="ck_execution_steps_attempt_7"),
        CheckConstraint("status ~ '[^[:space:]]'", name="ck_execution_steps_status_8"),
        CheckConstraint(
            "error_code ~ '[^[:space:]]'", name="ck_execution_steps_error_code_9"
        ),
        CheckConstraint(
            "checkpoint_ref ~ '[^[:space:]]'",
            name="ck_execution_steps_checkpoint_ref_10",
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    execution_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("executions.id", ondelete="RESTRICT")
    )
    node: Mapped[str] = mapped_column(Text)
    node_instance: Mapped[str] = mapped_column(Text)
    agent: Mapped[str] = mapped_column(Text)
    attempt: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(Text)
    error_code: Mapped[str | None] = mapped_column(Text)
    checkpoint_ref: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
