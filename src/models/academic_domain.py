from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Text,
    Uuid,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class AcademicDomain(Base):
    __tablename__ = "academic_domains"

    __table_args__ = (
        CheckConstraint(
            "length(trim(code)) > 0",
            name="ck_academic_domains_code_not_blank",
        ),
        CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_academic_domains_name_not_blank",
        ),
        CheckConstraint(
            """
            description IS NULL
            OR length(trim(description)) > 0
            """,
            name="ck_academic_domains_description_not_blank",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    code: Mapped[str] = mapped_column(
        Text,
        unique=True,
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        Text,
        unique=True,
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=true(),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
