from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy import (
    Enum as SqlEnum,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from src.enums import CaseFileStatus


class CaseFile(Base):
    __tablename__ = "case_files"

    __table_args__ = (
        UniqueConstraint(
            "id", "applicant_id", "process_type", name="uq_case_owner_process"
        ),
        UniqueConstraint(
            "id",
            "applicant_id",
            "target_study_plan_id",
            "process_type",
            name="uq_case_files_owner_plan_process",
        ),
        CheckConstraint(
            "process_type IN ('course_equivalency', 'proposal_validation')",
            name="ck_case_files_supported_process",
        ),
        Index(
            "ix_case_files_applicant_status",
            "applicant_id",
            "current_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    applicant_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    target_study_plan_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("study_plans.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    process_type: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    current_status: Mapped[CaseFileStatus] = mapped_column(
        SqlEnum(
            CaseFileStatus,
            name="ck_case_files_current_status",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda items: [item.value for item in items],
        ),
        default=CaseFileStatus.DRAFT,
        server_default=CaseFileStatus.DRAFT.value,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
