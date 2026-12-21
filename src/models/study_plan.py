from datetime import date
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.base import Base
from src.models.academic_base import Timestamps
from src.models.academic_program import AcademicProgram
from src.models.delivery_mode import DeliveryMode


class StudyPlan(Timestamps, Base):
    __tablename__ = "study_plans"
    __table_args__ = (
        UniqueConstraint(
            "program_id",
            "delivery_mode_id",
            "version",
            name="uq_study_plans_program_mode_version",
        ),
        Index(
            "uq_study_plan_unknown_mode",
            "program_id",
            "version",
            unique=True,
            postgresql_where=text("delivery_mode_id IS NULL"),
        ),
        CheckConstraint(
            "valid_until IS NULL OR valid_until >= valid_from",
            name="ck_study_plans_validity",
        ),
        CheckConstraint(
            "admission_until IS NULL OR admission_from IS NULL OR admission_until >= admission_from",
            name="ck_plan_admission_dates",
        ),
        CheckConstraint(
            "length(trim(version)) > 0", name="ck_study_plans_version_not_blank"
        ),
        CheckConstraint(
            "cycle_count IS NULL OR cycle_count > 0",
            name="ck_study_plans_cycle_count_positive",
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    program_id: Mapped[UUID] = mapped_column(
        ForeignKey("academic_programs.id", ondelete="RESTRICT")
    )
    # Las mallas históricas pueden carecer de modalidad documentada.
    delivery_mode_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("delivery_modes.id", ondelete="RESTRICT"), index=True
    )
    version: Mapped[str] = mapped_column(Text)
    graduation_language_requirement: Mapped[str | None] = mapped_column(Text)
    cycle_count: Mapped[int | None] = mapped_column(SmallInteger)
    valid_from: Mapped[date]
    valid_until: Mapped[date | None]
    admission_from: Mapped[date | None]
    admission_until: Mapped[date | None]
    is_active: Mapped[bool] = mapped_column(server_default=true())
    program: Mapped[AcademicProgram] = relationship(lazy="selectin")
    mode: Mapped[DeliveryMode | None] = relationship(lazy="selectin")

    @property
    def program_code(self) -> str:
        return self.program.code

    @property
    def program_name(self) -> str:
        return self.program.name

    @property
    def delivery_mode(self) -> str | None:
        return self.mode.name if self.mode else None
