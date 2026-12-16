from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class ExecutionProfile(Base):
    __tablename__ = "execution_profiles"
    __table_args__ = (
        ForeignKeyConstraint(
            ["agent_profile_id", "node"],
            ["agent_profiles.id", "agent_profiles.node"],
            ondelete="RESTRICT",
            name="fk_execution_profiles_agent_profile_id_1",
        ),
        UniqueConstraint(
            "execution_id",
            "node",
            "priority",
            name="uq_execution_profiles_execution_id_2",
        ),
        UniqueConstraint(
            "execution_id",
            "agent_profile_id",
            "node",
            name="uq_execution_profiles_execution_id_3",
        ),
        CheckConstraint("node ~ '[^[:space:]]'", name="ck_execution_profiles_node_4"),
        CheckConstraint("priority > 0", name="ck_execution_profiles_priority_5"),
    )
    execution_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("executions.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    agent_profile_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    node: Mapped[str] = mapped_column(Text)
    priority: Mapped[int] = mapped_column(Integer)
