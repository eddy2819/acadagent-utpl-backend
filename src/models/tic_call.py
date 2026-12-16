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
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from src.enums import TicCallStatus


class TicCall(Base):
    __tablename__ = "tic_calls"

    __table_args__ = (
        UniqueConstraint(
            "id",
            "survey_version_id",
            name="uq_tic_calls_id_survey_version",
        ),
        CheckConstraint(
            "length(trim(code)) > 0",
            name="ck_tic_calls_code_not_blank",
        ),
        CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_tic_calls_name_not_blank",
        ),
        CheckConstraint(
            """
            opens_at IS NULL
            OR closes_at IS NULL
            OR closes_at > opens_at
            """,
            name="ck_tic_calls_dates",
        ),
        CheckConstraint(
            """
            status <> 'open'
            OR (
                opens_at IS NOT NULL
                AND closes_at IS NOT NULL
            )
            """,
            name="ck_tic_calls_open_dates",
        ),
        Index(
            "ix_tic_calls_period_status",
            "academic_period_id",
            "status",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    academic_period_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "academic_periods.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    survey_version_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "tic_survey_versions.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    code: Mapped[str] = mapped_column(
        Text,
        unique=True,
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    opens_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    closes_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    status: Mapped[TicCallStatus] = mapped_column(
        SqlEnum(
            TicCallStatus,
            name="ck_tic_calls_status",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda items: [item.value for item in items],
        ),
        default=TicCallStatus.DRAFT,
        server_default=TicCallStatus.DRAFT.value,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
