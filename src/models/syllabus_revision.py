from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class SyllabusRevision(Base):
    __tablename__ = "syllabus_revisions"

    __table_args__ = (
        UniqueConstraint(
            "draft_id",
            "revision",
            name="uq_syllabus_revision_number",
        ),

        CheckConstraint(
            "revision >= 1",
            name="ck_syllabus_revision_positive",
        ),

        CheckConstraint(
            "jsonb_typeof(facts) = 'array'",
            name="ck_syllabus_revision_facts",
        ),

        CheckConstraint(
            "action IN ("
            "'extracted',"
            "'corrected',"
            "'approved',"
            "'rejected'"
            ")",
            name="ck_syllabus_revision_action",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    draft_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "syllabus_drafts.id",
            ondelete="RESTRICT",
        ),
        index=True,
    )

    revision: Mapped[int] = mapped_column(
        Integer
    )

    action: Mapped[str] = mapped_column(
        Text
    )

    facts: Mapped[list] = mapped_column(
        JSONB
    )

    observation: Mapped[str | None] = mapped_column(
        Text
    )

    actor_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "users.id",
            ondelete="RESTRICT",
        ),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
