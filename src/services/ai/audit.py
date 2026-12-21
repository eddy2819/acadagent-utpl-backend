"""Transactional audit restricted to identifiers and version numbers."""

from uuid import UUID

from sqlalchemy.orm import Session

from src.core.logging import request_id
from src.models.audit_event import AuditEvent


def record_change(db: Session, actor_id: UUID | None, entity, action: str) -> None:
    db.add(
        AuditEvent(
            actor_id=actor_id,
            action=f"ai.{action}",
            entity_type=entity.__tablename__,
            entity_id=entity.id,
            request_id=request_id.get(),
            details={"version": entity.version},
        )
    )
