from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, Integer, Text, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class AIConfiguration(Base):
    __tablename__ = "ai_configurations"
    __table_args__ = (
        CheckConstraint(
            "(code IN ('DOCUMENT_EXTRACTION','EMBEDDINGS') AND provider='ollama' AND mode='local') OR (code IN ('ORCHESTRATOR','ORCHESTRATOR_REVIEW','ORCHESTRATOR_FINAL_REVIEW','HOMOLOGATION','TIC_VALIDATION') AND provider='google' AND mode='cloud')",
            name="ck_ai_role_provider",
        ),
        CheckConstraint(
            "timeout_ms BETWEEN 1000 AND 600000 AND max_retries BETWEEN 0 AND 10",
            name="ck_ai_runtime_limits",
        ),
        CheckConstraint(
            "CASE WHEN code='EMBEDDINGS' THEN parameters ? 'batch_size' AND jsonb_typeof(parameters->'batch_size')='number' AND NOT parameters ? 'max_output_tokens' ELSE parameters ? 'max_output_tokens' AND jsonb_typeof(parameters->'max_output_tokens')='number' AND NOT parameters ? 'batch_size' AND COALESCE(parameters->'structured_output','true'::jsonb)='true'::jsonb END",
            name="ck_ai_role_parameters",
        ),
        CheckConstraint(
            "verification IS NULL OR (published_at IS NOT NULL AND jsonb_typeof(verification)='object' AND verification ? 'checked_at' AND verification ? 'fingerprint')",
            name="ck_ai_verification",
        ),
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
    verification: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
