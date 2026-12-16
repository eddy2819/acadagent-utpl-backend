from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class ModelCall(Base):
    __tablename__ = "model_calls"
    __table_args__ = (
        UniqueConstraint(
            "routing_decision_id", name="uq_model_calls_routing_decision_i_1"
        ),
        CheckConstraint("decision = 'allow'", name="ck_model_calls_decision_2"),
        ForeignKeyConstraint(
            ["routing_decision_id", "decision"],
            ["routing_decisions.id", "routing_decisions.decision"],
            ondelete="RESTRICT",
            name="fk_model_calls_routing_decision_i_3",
        ),
        CheckConstraint(
            "(estimated_cost IS NULL AND currency IS NULL) OR (estimated_cost IS NOT NULL AND currency IS NOT NULL AND currency ~ '^[A-Z]{3}$')",
            name="ck_model_calls__4",
        ),
        CheckConstraint("decision ~ '[^[:space:]]'", name="ck_model_calls_decision_5"),
        CheckConstraint("status ~ '[^[:space:]]'", name="ck_model_calls_status_6"),
        CheckConstraint("latency_ms >= 0", name="ck_model_calls_latency_ms_7"),
        CheckConstraint("input_tokens >= 0", name="ck_model_calls_input_tokens_8"),
        CheckConstraint("output_tokens >= 0", name="ck_model_calls_output_tokens_9"),
        CheckConstraint(
            "jsonb_typeof(parameters) = 'object'", name="ck_model_calls_jsonb_typeof_10"
        ),
        CheckConstraint(
            "hmac_key_id ~ '[^[:space:]]'", name="ck_model_calls_hmac_key_id_11"
        ),
        CheckConstraint(
            "error_code ~ '[^[:space:]]'", name="ck_model_calls_error_code_12"
        ),
        CheckConstraint(
            "estimated_cost::text NOT IN ('NaN','Infinity','-Infinity')",
            name="ck_model_calls_estimated_cost_13",
        ),
        CheckConstraint("estimated_cost >= 0", name="ck_model_calls_estimated_cost_14"),
        CheckConstraint("currency ~ '[^[:space:]]'", name="ck_model_calls_currency_15"),
        CheckConstraint(
            "tariff_version ~ '[^[:space:]]'", name="ck_model_calls_tariff_version_16"
        ),
        CheckConstraint(
            "temperature::text NOT IN ('NaN','Infinity','-Infinity')",
            name="ck_model_calls_temperature_17",
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    routing_decision_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    decision: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    parameters: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    seed: Mapped[int | None] = mapped_column(BigInteger)
    hmac_key_id: Mapped[str | None] = mapped_column(Text)
    output_valid: Mapped[bool | None] = mapped_column(Boolean)
    error_code: Mapped[str | None] = mapped_column(Text)
    estimated_cost: Mapped[Decimal | None] = mapped_column(Numeric(14, 6))
    currency: Mapped[str | None] = mapped_column(Text)
    tariff_version: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    temperature: Mapped[Decimal | None] = mapped_column(Numeric)
