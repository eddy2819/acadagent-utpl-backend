from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Text,
    Uuid,
    func,
)
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from src.enums import ProfileDomainUsage


class TicProfileDomain(Base):
    __tablename__ = "tic_profile_domains"

    __table_args__ = (
        CheckConstraint(
            """
            other_detail IS NULL
            OR length(trim(other_detail)) > 0
            """,
            name="ck_tic_profile_domains_other_detail",
        ),
        Index(
            "ix_tic_profile_domains_domain_usage",
            "domain_id",
            "usage_type",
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

    domain_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "academic_domains.id",
            ondelete="RESTRICT",
        ),
        primary_key=True,
    )

    usage_type: Mapped[ProfileDomainUsage] = mapped_column(
        SqlEnum(
            ProfileDomainUsage,
            name="ck_tic_profile_domains_usage",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda items: [item.value for item in items],
        ),
        primary_key=True,
    )

    other_detail: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
