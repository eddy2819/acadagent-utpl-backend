from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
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


class RoutingDecision(Base):
    __tablename__ = "routing_decisions"
    __table_args__ = (
        UniqueConstraint("step_id", "attempt", name="uq_routing_decisions_step_id_1"),
        CheckConstraint(
            "destination IN ('local','cloud')",
            name="ck_routing_decisions_destination_2",
        ),
        CheckConstraint(
            "decision IN ('allow','block')", name="ck_routing_decisions_decision_3"
        ),
        CheckConstraint(
            "decision <> 'allow' OR destination <> 'cloud' OR anonymized",
            name="ck_routing_decisions_decision_4",
        ),
        UniqueConstraint("id", "decision", name="uq_routing_decisions_id_5"),
        ForeignKeyConstraint(
            ["step_id", "execution_id", "node"],
            [
                "execution_steps.id",
                "execution_steps.execution_id",
                "execution_steps.node",
            ],
            ondelete="RESTRICT",
            name="fk_routing_decisions_step_id_6",
        ),
        ForeignKeyConstraint(
            ["execution_id", "agent_profile_id", "node"],
            [
                "execution_profiles.execution_id",
                "execution_profiles.agent_profile_id",
                "execution_profiles.node",
            ],
            ondelete="RESTRICT",
            name="fk_routing_decisions_execution_id_7",
        ),
        CheckConstraint("attempt > 0", name="ck_routing_decisions_attempt_8"),
        CheckConstraint(
            "destination ~ '[^[:space:]]'", name="ck_routing_decisions_destination_9"
        ),
        CheckConstraint(
            "decision ~ '[^[:space:]]'", name="ck_routing_decisions_decision_10"
        ),
        CheckConstraint(
            "reason_code ~ '[^[:space:]]'", name="ck_routing_decisions_reason_code_11"
        ),
        CheckConstraint("node ~ '[^[:space:]]'", name="ck_routing_decisions_node_12"),
        Index("ix_routing_decisions_policy_id_13", "policy_id"),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    step_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    agent_profile_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    policy_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ai_policies.id", ondelete="RESTRICT")
    )
    attempt: Mapped[int] = mapped_column(Integer)
    destination: Mapped[str] = mapped_column(Text)
    decision: Mapped[str] = mapped_column(Text)
    reason_code: Mapped[str] = mapped_column(Text)
    anonymized: Mapped[bool] = mapped_column(Boolean)
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    execution_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    node: Mapped[str] = mapped_column(Text)
