from datetime import date
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, Date, ForeignKey, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from sqlalchemy import (
    UniqueConstraint,
    func,
    text,
)

from sqlalchemy.dialects.postgresql import (
    ExcludeConstraint,
)


class TargetSyllabus(Base):
    __tablename__ = "target_syllabi"

    __table_args__ = (
        CheckConstraint(
            "minimum_contents NOT IN ('{}'::jsonb, '[]'::jsonb)",
            name="ck_syllabi_nonempty_contents",
        ),
        CheckConstraint(
            "valid_until IS NULL OR valid_until >= valid_from",
            name="ck_target_syllabi_validity",
        ),
        CheckConstraint(
            "jsonb_typeof(minimum_contents) IN ('object', 'array')",
            name="ck_target_syllabi_minimum_contents_structure",
        ),
        CheckConstraint(
            "learning_outcomes IS NULL OR "
            "jsonb_typeof(learning_outcomes) IN ('object', 'array')",
            name="ck_target_syllabi_learning_outcomes_structure",
        ),
        CheckConstraint(
            "hours_by_component IS NULL OR jsonb_typeof(hours_by_component) = 'object'",
            name="ck_target_syllabi_hours_structure",
        ),
        CheckConstraint(
            "competencies IS NULL OR jsonb_typeof(competencies) IN ('object', 'array')",
            name="ck_target_syllabi_competencies_structure",
        ),
                UniqueConstraint(
            "study_plan_course_id",
            "document_version_id",
            name="uq_target_syllabus_course_document",
        ),

        ExcludeConstraint(
            ("study_plan_course_id", "="),
            (
                func.daterange(
                    text("valid_from"),
                    text("valid_until"),
                    text("'[]'"),
                ),
                "&&",
            ),
            using="gist",
            name="ex_target_syllabus_validity",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    study_plan_course_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("study_plan_courses.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    document_version_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("document_versions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    minimum_contents: Mapped[dict[str, Any] | list[Any]] = mapped_column(
        JSONB(none_as_null=True),
        nullable=False,
    )

    learning_outcomes: Mapped[dict[str, Any] | list[Any] | None] = mapped_column(
        JSONB(none_as_null=True),
        nullable=True,
    )

    hours_by_component: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True),
        nullable=True,
    )

    competencies: Mapped[dict[str, Any] | list[Any] | None] = mapped_column(
        JSONB(none_as_null=True),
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
    academic_source_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "academic_sources.id",
            ondelete="RESTRICT",
        ),
        nullable=True,
        index=True,
    )
