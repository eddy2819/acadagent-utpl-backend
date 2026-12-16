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
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class ToolCall(Base):
    __tablename__ = "tool_calls"
    __table_args__ = (
        UniqueConstraint(
            "step_id", "call_key", "attempt", name="uq_tool_calls_step_id_1"
        ),
        CheckConstraint("tool_name ~ '[^[:space:]]'", name="ck_tool_calls_tool_name_2"),
        CheckConstraint(
            "tool_version ~ '[^[:space:]]'", name="ck_tool_calls_tool_version_3"
        ),
        CheckConstraint("call_key ~ '[^[:space:]]'", name="ck_tool_calls_call_key_4"),
        CheckConstraint("attempt > 0", name="ck_tool_calls_attempt_5"),
        CheckConstraint("status ~ '[^[:space:]]'", name="ck_tool_calls_status_6"),
        CheckConstraint(
            "jsonb_typeof(output_summary) = 'object'",
            name="ck_tool_calls_jsonb_typeof_7",
        ),
        CheckConstraint("latency_ms >= 0", name="ck_tool_calls_latency_ms_8"),
        CheckConstraint(
            "error_code ~ '[^[:space:]]'", name="ck_tool_calls_error_code_9"
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    step_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("execution_steps.id", ondelete="RESTRICT")
    )
    tool_name: Mapped[str] = mapped_column(Text)
    tool_version: Mapped[str] = mapped_column(Text)
    call_key: Mapped[str] = mapped_column(Text)
    attempt: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(Text)
    output_summary: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    error_code: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
