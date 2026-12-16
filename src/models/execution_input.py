from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class ExecutionInput(Base):
    __tablename__ = "execution_inputs"
    __table_args__ = (
        CheckConstraint(
            "schema_version ~ '[^[:space:]]'",
            name="ck_execution_inputs_schema_version_2",
        ),
        CheckConstraint(
            "code_commit ~ '[^[:space:]]'", name="ck_execution_inputs_code_commit_3"
        ),
        CheckConstraint(
            "manifest_hash ~ '^[0-9a-f]{64}$'",
            name="ck_execution_inputs_manifest_hash_4",
        ),
    )
    execution_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("executions.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    schema_version: Mapped[str] = mapped_column(Text)
    code_commit: Mapped[str] = mapped_column(Text)
    cutoff_date: Mapped[date] = mapped_column(Date)
    manifest_hash: Mapped[str] = mapped_column(Text)
    frozen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
