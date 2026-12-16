from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Uuid,
    func,
)
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from src.enums import CourseDomainSource


class CourseDomain(Base):
    __tablename__ = "course_domains"

    course_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "study_plan_courses.id",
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
        index=True,
    )

    source: Mapped[CourseDomainSource] = mapped_column(
        SqlEnum(
            CourseDomainSource,
            name="ck_course_domains_source",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda items: [item.value for item in items],
        ),
        default=CourseDomainSource.MANUAL,
        server_default=CourseDomainSource.MANUAL.value,
        nullable=False,
    )

    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
