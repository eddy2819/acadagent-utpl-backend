from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    LargeBinary,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class TicRestrictedAnswer(Base):
    __tablename__ = "tic_restricted_answers"

    __table_args__ = (
        CheckConstraint(
            "octet_length(protected_answers) > 0",
            name="ck_tic_restricted_answers_not_empty",
        ),
        CheckConstraint(
            "length(trim(key_version)) > 0",
            name="ck_tic_restricted_answers_key_version",
        ),
    )

    profile_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "tic_academic_profiles.id",
            ondelete="RESTRICT",
        ),
        primary_key=True,
    )

    protected_answers: Mapped[bytes] = mapped_column(
        LargeBinary,
        nullable=False,
    )

    key_version: Mapped[str] = mapped_column(
        Text,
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
