from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class AIPolicy(Base):
    __tablename__ = "ai_policies"
    __table_args__ = (
        UniqueConstraint("code", "version", name="uq_ai_policies_code_1"),
        CheckConstraint(
            "valid_until IS NULL OR valid_until > approved_at",
            name="ck_ai_policies_valid_until_2",
        ),
        CheckConstraint("code ~ '[^[:space:]]'", name="ck_ai_policies_code_3"),
        CheckConstraint("version > 0", name="ck_ai_policies_version_4"),
        CheckConstraint(
            "process_type IN ('course_equivalency','proposal_validation')",
            name="ck_ai_policies_process_type_5",
        ),
        CheckConstraint(
            "jsonb_typeof(allowed_fields) = 'array'",
            name="ck_ai_policies_jsonb_typeof_6",
        ),
        CheckConstraint(
            "filter_version ~ '[^[:space:]]'", name="ck_ai_policies_filter_version_7"
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    code: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer)
    process_type: Mapped[str] = mapped_column(Text)
    allow_cloud: Mapped[bool] = mapped_column(Boolean)
    allowed_fields: Mapped[list] = mapped_column(JSONB(none_as_null=True))
    filter_version: Mapped[str] = mapped_column(Text)
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
