from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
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


class Retrieval(Base):
    __tablename__ = "retrievals"
    __table_args__ = (
        UniqueConstraint("id", "index_profile_id", name="uq_retrievals_id_1"),
        CheckConstraint(
            "query_hmac ~ '^[0-9a-f]{64}$'", name="ck_retrievals_query_hmac_2"
        ),
        CheckConstraint(
            "key_version ~ '[^[:space:]]'", name="ck_retrievals_key_version_3"
        ),
        CheckConstraint("top_k > 0", name="ck_retrievals_top_k_4"),
        CheckConstraint("metric ~ '[^[:space:]]'", name="ck_retrievals_metric_5"),
        CheckConstraint(
            "threshold::text NOT IN ('NaN','Infinity','-Infinity')",
            name="ck_retrievals_threshold_6",
        ),
        CheckConstraint(
            "jsonb_typeof(filters) = 'object'", name="ck_retrievals_jsonb_typeof_7"
        ),
        CheckConstraint("latency_ms >= 0", name="ck_retrievals_latency_ms_8"),
        Index("ix_retrievals_step_id_9", "step_id"),
        Index("ix_retrievals_index_profile_id_10", "index_profile_id"),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    step_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("execution_steps.id", ondelete="RESTRICT")
    )
    index_profile_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("index_profiles.id", ondelete="RESTRICT")
    )
    query_hmac: Mapped[str] = mapped_column(Text)
    key_version: Mapped[str] = mapped_column(Text)
    top_k: Mapped[int] = mapped_column(Integer)
    metric: Mapped[str] = mapped_column(Text)
    threshold: Mapped[Decimal | None] = mapped_column(Numeric)
    filters: Mapped[dict] = mapped_column(JSONB(none_as_null=True))
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
