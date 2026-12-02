from datetime import date
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    SmallInteger,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class StudyPlan(Base):
    __tablename__ = "study_plans"

    __table_args__ = (
        UniqueConstraint(
            "program_code",
            "delivery_mode",
            "version",
            name="uq_study_plans_program_mode_version",
        ),
        CheckConstraint(
            "valid_until IS NULL OR valid_until >= valid_from",
            name="ck_study_plans_validity",
        ),
        CheckConstraint(
            "length(trim(program_code)) > 0",
            name="ck_study_plans_program_code_not_blank",
        ),
        CheckConstraint(
            "length(trim(program_name)) > 0",
            name="ck_study_plans_program_name_not_blank",
        ),
        CheckConstraint(
            "length(trim(version)) > 0",
            name="ck_study_plans_version_not_blank",
        ),
        CheckConstraint(
            "delivery_mode IS NULL OR length(trim(delivery_mode)) > 0",
            name="ck_study_plans_delivery_mode_not_blank",
        ),
        CheckConstraint(
            "cycle_count IS NULL OR cycle_count > 0",
            name="ck_study_plans_cycle_count_positive",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    program_code: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    program_name: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    version: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # Temporalmente opcional para conservar registros anteriores.
    delivery_mode: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    cycle_count: Mapped[int | None] = mapped_column(
        SmallInteger,
        nullable=True,
    )

    valid_from: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )

    valid_until: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )
