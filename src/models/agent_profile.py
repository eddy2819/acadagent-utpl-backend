from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class AgentProfile(Base):
    __tablename__ = "agent_profiles"
    __table_args__ = (
        UniqueConstraint(
            "agent",
            "node",
            "workflow_version",
            "version",
            name="uq_agent_profiles_agent_1",
        ),
        UniqueConstraint("id", "node", name="uq_agent_profiles_id_2"),
        CheckConstraint("agent ~ '[^[:space:]]'", name="ck_agent_profiles_agent_3"),
        CheckConstraint("node ~ '[^[:space:]]'", name="ck_agent_profiles_node_4"),
        CheckConstraint(
            "workflow_version ~ '[^[:space:]]'",
            name="ck_agent_profiles_workflow_version_5",
        ),
        CheckConstraint("version > 0", name="ck_agent_profiles_version_6"),
        CheckConstraint("token_limit > 0", name="ck_agent_profiles_token_limit_7"),
        Index("ix_agent_profiles_configuration_id_8", "configuration_id"),
        Index("ix_agent_profiles_template_id_9", "template_id"),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    agent: Mapped[str] = mapped_column(Text)
    node: Mapped[str] = mapped_column(Text)
    workflow_version: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer)
    token_limit: Mapped[int] = mapped_column(Integer)
    configuration_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ai_configurations.id", ondelete="RESTRICT")
    )
    template_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ai_templates.id", ondelete="RESTRICT")
    )
