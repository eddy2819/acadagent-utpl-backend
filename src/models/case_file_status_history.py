from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy import (
    Enum as SqlEnum,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from src.enums import CaseFileStatus


class CaseFileStatusHistory(Base):
    __tablename__ = "case_file_status_history"

    __table_args__ = (
        CheckConstraint(
            """
            previous_status IS NULL
            OR previous_status <> new_status
            """,
            name="ck_case_file_history_status_change",
        ),
        CheckConstraint(
            "reason IS NULL OR length(trim(reason)) > 0",
            name="ck_case_file_history_reason_not_blank",
        ),
        Index(
            "ix_case_file_history_case_date",
            "case_file_id",
            "changed_at",
        ),
        Index(
            "uq_case_file_history_initial_status",
            "case_file_id",
            unique=True,
            postgresql_where=text("previous_status IS NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    case_file_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("case_files.id", ondelete="RESTRICT"),
        nullable=False,
    )

    previous_status: Mapped[CaseFileStatus | None] = mapped_column(
        SqlEnum(
            CaseFileStatus,
            name="ck_case_file_history_previous_status",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda items: [item.value for item in items],
        ),
        nullable=True,
    )

    new_status: Mapped[CaseFileStatus] = mapped_column(
        SqlEnum(
            CaseFileStatus,
            name="ck_case_file_history_new_status",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda items: [item.value for item in items],
        ),
        nullable=False,
    )

    changed_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
