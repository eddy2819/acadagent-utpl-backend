from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Numeric,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class RubricCriterionLevel(Base):
    __tablename__ = "rubric_criterion_levels"
    __table_args__ = (
        UniqueConstraint(
            "criterion_id", "value", name="uq_rubric_criterion_levels_criterion_id_1"
        ),
        UniqueConstraint("id", "criterion_id", name="uq_rubric_criterion_levels_id_2"),
        CheckConstraint(
            "label ~ '[^[:space:]]'", name="ck_rubric_criterion_levels_label_3"
        ),
        CheckConstraint(
            "value::text NOT IN ('NaN','Infinity','-Infinity')",
            name="ck_rubric_criterion_levels_value_4",
        ),
        CheckConstraint(
            "descriptor ~ '[^[:space:]]'",
            name="ck_rubric_criterion_levels_descriptor_5",
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    criterion_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("rubric_criteria.id", ondelete="RESTRICT")
    )
    label: Mapped[str] = mapped_column(Text)
    value: Mapped[Decimal] = mapped_column(Numeric)
    descriptor: Mapped[str] = mapped_column(Text)
