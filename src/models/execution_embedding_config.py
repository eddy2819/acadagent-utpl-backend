from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, func
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class ExecutionEmbeddingConfig(Base):
    __tablename__ = "execution_embedding_configs"
    __table_args__ = (Index("ix_execution_embedding_config", "configuration_id"),)
    execution_id: Mapped[UUID] = mapped_column(
        ForeignKey("executions.id", ondelete="RESTRICT"), primary_key=True
    )
    configuration_id: Mapped[UUID] = mapped_column(
        ForeignKey("ai_configurations.id", ondelete="RESTRICT")
    )
    bound_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
