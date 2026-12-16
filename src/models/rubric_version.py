from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class RubricVersion(Base):
    __tablename__ = "rubric_versions"
    __table_args__ = (
        UniqueConstraint("code", "version", name="uq_rubric_versions_code_1"),
        CheckConstraint(
            "expected_weight > 0", name="ck_rubric_versions_expected_weight_2"
        ),
        UniqueConstraint("id", "stage", "process_type", name="uq_rubric_versions_id_3"),
        CheckConstraint("code ~ '[^[:space:]]'", name="ck_rubric_versions_code_4"),
        CheckConstraint("version > 0", name="ck_rubric_versions_version_5"),
        CheckConstraint(
            "process_type IN ('course_equivalency','proposal_validation')",
            name="ck_rubric_versions_process_type_6",
        ),
        CheckConstraint("stage ~ '[^[:space:]]'", name="ck_rubric_versions_stage_7"),
        CheckConstraint(
            "weight_unit ~ '[^[:space:]]'", name="ck_rubric_versions_weight_unit_8"
        ),
        CheckConstraint(
            "expected_weight::text NOT IN ('NaN','Infinity','-Infinity')",
            name="ck_rubric_versions_expected_weight_9",
        ),
        CheckConstraint(
            "calculation_method ~ '[^[:space:]]'",
            name="ck_rubric_versions_calculation_method_10",
        ),
        CheckConstraint(
            "jsonb_typeof(rounding_rules) = 'object'",
            name="ck_rubric_versions_jsonb_typeof_11",
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    code: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer)
    process_type: Mapped[str] = mapped_column(Text)
    stage: Mapped[str] = mapped_column(Text)
    weight_unit: Mapped[str] = mapped_column(Text)
    expected_weight: Mapped[Decimal] = mapped_column(Numeric)
    calculation_method: Mapped[str] = mapped_column(Text)
    rounding_rules: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
