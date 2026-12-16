from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class RubricCriterion(Base):
    __tablename__ = "rubric_criteria"
    __table_args__ = (
        UniqueConstraint(
            "rubric_version_id", "code", name="uq_rubric_criteria_rubric_version_id_1"
        ),
        UniqueConstraint(
            "rubric_version_id",
            "position",
            name="uq_rubric_criteria_rubric_version_id_2",
        ),
        UniqueConstraint("id", "rubric_version_id", name="uq_rubric_criteria_id_3"),
        CheckConstraint("weight > 0", name="ck_rubric_criteria_weight_4"),
        CheckConstraint("max_value > min_value", name="ck_rubric_criteria_max_value_5"),
        CheckConstraint("code ~ '[^[:space:]]'", name="ck_rubric_criteria_code_6"),
        CheckConstraint("name ~ '[^[:space:]]'", name="ck_rubric_criteria_name_7"),
        CheckConstraint(
            "description ~ '[^[:space:]]'", name="ck_rubric_criteria_description_8"
        ),
        CheckConstraint(
            "weight::text NOT IN ('NaN','Infinity','-Infinity')",
            name="ck_rubric_criteria_weight_9",
        ),
        CheckConstraint("position > 0", name="ck_rubric_criteria_position_10"),
        CheckConstraint(
            "min_value::text NOT IN ('NaN','Infinity','-Infinity')",
            name="ck_rubric_criteria_min_value_11",
        ),
        CheckConstraint(
            "max_value::text NOT IN ('NaN','Infinity','-Infinity')",
            name="ck_rubric_criteria_max_value_12",
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    rubric_version_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("rubric_versions.id", ondelete="RESTRICT")
    )
    code: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    weight: Mapped[Decimal] = mapped_column(Numeric)
    position: Mapped[int] = mapped_column(Integer)
    min_value: Mapped[Decimal] = mapped_column(Numeric)
    max_value: Mapped[Decimal] = mapped_column(Numeric)
