from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Numeric,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class RubricResultBand(Base):
    __tablename__ = "rubric_result_bands"
    __table_args__ = (
        CheckConstraint(
            "lower_bound < upper_bound", name="ck_rubric_result_bands_lower_bound_1"
        ),
        UniqueConstraint(
            "rubric_version_id",
            "lower_bound",
            name="uq_rubric_result_bands_rubric_version_id_2",
        ),
        CheckConstraint(
            "lower_bound::text NOT IN ('NaN','Infinity','-Infinity')",
            name="ck_rubric_result_bands_lower_bound_3",
        ),
        CheckConstraint(
            "upper_bound::text NOT IN ('NaN','Infinity','-Infinity')",
            name="ck_rubric_result_bands_upper_bound_4",
        ),
        CheckConstraint(
            "result ~ '[^[:space:]]'", name="ck_rubric_result_bands_result_5"
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    rubric_version_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("rubric_versions.id", ondelete="RESTRICT")
    )
    lower_bound: Mapped[Decimal] = mapped_column(Numeric)
    upper_bound: Mapped[Decimal] = mapped_column(Numeric)
    include_lower: Mapped[bool] = mapped_column(Boolean)
    include_upper: Mapped[bool] = mapped_column(Boolean)
    result: Mapped[str] = mapped_column(Text)
