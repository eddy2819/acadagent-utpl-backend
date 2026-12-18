from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    false,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from src.enums import (
    AcademicDataSource,
    AcademicRecordStatus,
    AcademicVerificationStatus,
    PlanIdentificationMethod,
)
from src.models.academic_base import Timestamps, enum_type


class StudentAcademicRecord(Timestamps, Base):
    __tablename__ = "student_academic_records"
    __table_args__ = (
        CheckConstraint(
            "current_cycle IS NULL OR current_cycle > 0", name="ck_record_cycle"
        ),
        CheckConstraint(
            "ended_at IS NULL OR (started_at IS NOT NULL AND ended_at >= started_at)",
            name="ck_record_dates",
        ),
        CheckConstraint(
            "NOT is_primary OR status='active'", name="ck_record_primary_active"
        ),
        CheckConstraint(
            "status <> 'active' OR ended_at IS NULL", name="ck_record_active_dates"
        ),
        CheckConstraint(
            "(verification_status='verified' AND verified_at IS NOT NULL AND (verified_by IS NOT NULL OR data_source='institutional_api')) OR (verification_status<>'verified' AND verified_at IS NULL AND verified_by IS NULL)",
            name="ck_record_verification",
        ),
        CheckConstraint(
            "verified_by IS NULL OR verified_by<>student_id",
            name="ck_record_no_self_verification",
        ),
        Index(
            "uq_record_primary",
            "student_id",
            unique=True,
            postgresql_where=text("is_primary"),
        ),
        Index(
            "uq_record_active_plan",
            "student_id",
            "study_plan_id",
            unique=True,
            postgresql_where=text("status='active'"),
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    student_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    study_plan_id: Mapped[UUID] = mapped_column(
        ForeignKey("study_plans.id", ondelete="RESTRICT"), index=True
    )
    admission_period_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("academic_periods.id", ondelete="RESTRICT")
    )
    current_cycle: Mapped[int | None] = mapped_column(SmallInteger)
    status: Mapped[AcademicRecordStatus] = mapped_column(
        enum_type(AcademicRecordStatus, "ck_record_status"), server_default="active"
    )
    is_primary: Mapped[bool] = mapped_column(server_default=false())
    started_at: Mapped[date | None]
    ended_at: Mapped[date | None]
    data_source: Mapped[AcademicDataSource] = mapped_column(
        enum_type(AcademicDataSource, "ck_record_source"), server_default="student"
    )
    identification_method: Mapped[PlanIdentificationMethod] = mapped_column(
        enum_type(PlanIdentificationMethod, "ck_record_identification"),
        server_default="manual",
    )
    verification_status: Mapped[AcademicVerificationStatus] = mapped_column(
        enum_type(AcademicVerificationStatus, "ck_record_verification_status"),
        server_default="declared",
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
