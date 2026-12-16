from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class TicSurveyVersion(Base):
    __tablename__ = "tic_survey_versions"

    __table_args__ = (
        UniqueConstraint(
            "code",
            "version",
            name="uq_tic_survey_versions_code_version",
        ),
        CheckConstraint(
            "version >= 1",
            name="ck_tic_survey_versions_version_positive",
        ),
        CheckConstraint(
            "length(trim(code)) > 0",
            name="ck_tic_survey_versions_code_not_blank",
        ),
        CheckConstraint(
            "length(trim(title)) > 0",
            name="ck_tic_survey_versions_title_not_blank",
        ),
        CheckConstraint(
            """
            jsonb_typeof(question_definition) = 'object'
            AND question_definition ? 'sections'
            AND jsonb_typeof(
                question_definition -> 'sections'
            ) = 'array'
            AND question_definition -> 'sections' <> '[]'::jsonb
            """,
            name="ck_tic_survey_versions_definition",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    code: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    title: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    question_definition: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
    )

    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
