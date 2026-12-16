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
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class AuditEvent(Base):
    __tablename__ = "audit_events"

    __table_args__ = (
        CheckConstraint(
            "length(trim(action)) > 0",
            name="ck_audit_events_action_not_blank",
        ),
        CheckConstraint(
            "length(trim(entity_type)) > 0",
            name="ck_audit_events_entity_type_not_blank",
        ),
        CheckConstraint(
            """
            request_id IS NULL
            OR length(trim(request_id)) > 0
            """,
            name="ck_audit_events_request_id_not_blank",
        ),
        CheckConstraint(
            """
            details IS NULL
            OR jsonb_typeof(details) = 'object'
            """,
            name="ck_audit_events_details_object",
        ),
        Index(
            "ix_audit_events_entity_date",
            "entity_type",
            "entity_id",
            "occurred_at",
        ),
        Index(
            "ix_audit_events_actor_date",
            "actor_id",
            "occurred_at",
        ),
        Index(
            "ix_audit_events_action_date",
            "action",
            "occurred_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    actor_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    action: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    entity_type: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    entity_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
    )

    request_id: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        index=True,
    )

    details: Mapped[dict | None] = mapped_column(
        JSONB(none_as_null=True),
        nullable=True,
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
