from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from src.enums import TicProfileStatus


class TicAcademicProfile(Base):
    __tablename__ = "tic_academic_profiles"

    __table_args__ = (
        UniqueConstraint(
            "id",
            "student_id",
            "tic_call_id",
            "study_plan_id",
            name="uq_tic_profile_owner_call_plan",
        ),
        ForeignKeyConstraint(
            ["tic_call_id", "survey_version_id"],
            [
                "tic_calls.id",
                "tic_calls.survey_version_id",
            ],
            name="fk_tic_profiles_call_survey",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "student_id",
            "tic_call_id",
            "version_number",
            name="uq_tic_profiles_student_call_version",
        ),
        CheckConstraint(
            "version_number >= 1",
            name="ck_tic_profiles_version_positive",
        ),
        CheckConstraint(
            "jsonb_typeof(academic_answers) = 'object'",
            name="ck_tic_profiles_answers_object",
        ),
        CheckConstraint(
            """
            (
                status = 'draft'
                AND submitted_at IS NULL
            )
            OR
            (
                status IN ('submitted', 'superseded')
                AND submitted_at IS NOT NULL
            )
            """,
            name="ck_tic_profiles_status_submitted_at",
        ),
        CheckConstraint(
            """
              status = 'draft'
              OR jsonb_strip_nulls(academic_answers) <> '{}'::jsonb
            """,
            name="ck_tic_profiles_submitted_answers",
        ),
        CheckConstraint(
            """
            NOT (
                academic_answers ?| ARRAY[
                    'gender',
                    'residence',
                    'project_location',
                    'additional_comments',
                    'experience_domains',
                    'proposal_domains',
                    'study_plan_id'
                ]
            )
            """,
            name="ck_tic_profiles_excluded_fields",
        ),
        Index(
            "uq_tic_profiles_active_draft",
            "student_id",
            "tic_call_id",
            unique=True,
            postgresql_where=text("status = 'draft'"),
        ),
        Index(
            "uq_tic_profiles_active_submitted",
            "student_id",
            "tic_call_id",
            unique=True,
            postgresql_where=text("status = 'submitted'"),
        ),
        Index(
            "ix_tic_profiles_call_status",
            "tic_call_id",
            "status",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    student_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    tic_call_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    survey_version_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )

    study_plan_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "study_plans.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    version_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    status: Mapped[TicProfileStatus] = mapped_column(
        SqlEnum(
            TicProfileStatus,
            name="ck_tic_profiles_status",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda items: [item.value for item in items],
        ),
        default=TicProfileStatus.DRAFT,
        server_default=TicProfileStatus.DRAFT.value,
        nullable=False,
    )

    academic_answers: Mapped[dict] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False,
    )

    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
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
