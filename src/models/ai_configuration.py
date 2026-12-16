from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, Integer, Text, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class AIConfiguration(Base):
    __tablename__ = "ai_configurations"
    __table_args__ = (
        UniqueConstraint("code", "version", name="uq_ai_configurations_code_1"),
        CheckConstraint(
            "mode IN ('local','cloud')", name="ck_ai_configurations_mode_2"
        ),
        CheckConstraint("code ~ '[^[:space:]]'", name="ck_ai_configurations_code_3"),
        CheckConstraint("version > 0", name="ck_ai_configurations_version_4"),
        CheckConstraint("mode ~ '[^[:space:]]'", name="ck_ai_configurations_mode_5"),
        CheckConstraint(
            "provider ~ '[^[:space:]]'", name="ck_ai_configurations_provider_6"
        ),
        CheckConstraint("model ~ '[^[:space:]]'", name="ck_ai_configurations_model_7"),
        CheckConstraint(
            "model_version ~ '[^[:space:]]'",
            name="ck_ai_configurations_model_version_8",
        ),
        CheckConstraint(
            "jsonb_typeof(parameters) = 'object'",
            name="ck_ai_configurations_jsonb_typeof_9",
        ),
        CheckConstraint("timeout_ms > 0", name="ck_ai_configurations_timeout_ms_10"),
        CheckConstraint("max_retries >= 0", name="ck_ai_configurations_max_retries_11"),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    code: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer)
    mode: Mapped[str] = mapped_column(Text)
    provider: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(Text)
    model_version: Mapped[str] = mapped_column(Text)
    parameters: Mapped[dict] = mapped_column(JSONB(none_as_null=True))
    timeout_ms: Mapped[int] = mapped_column(Integer)
    max_retries: Mapped[int] = mapped_column(Integer)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
