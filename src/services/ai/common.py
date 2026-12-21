"""Shared utilities for AI configuration services."""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.ai.exceptions import AIConfigurationError


def utc_now() -> datetime:
    return datetime.now(UTC)


def lock_resource(
    db: Session,
    resource: str,
) -> None:
    """Serialize concurrent changes to the same resource."""

    statement = select(
        func.pg_advisory_xact_lock(
            func.hashtextextended(resource, 0)
        )
    )

    db.execute(statement)


def next_version(
    db: Session,
    model,
    code: str,
) -> int:
    lock_resource(
        db,
        f"{model.__tablename__}:{code}",
    )

    statement = select(
        func.max(model.version)
    ).where(
        model.code == code
    )

    current = db.scalar(statement)

    return (current or 0) + 1


def ensure_published(
    published_at: datetime | None,
    resource_name: str,
) -> None:
    if published_at is None:
        raise AIConfigurationError(
            f"{resource_name} todavía no está publicado."
        )

    if published_at > utc_now():
        raise AIConfigurationError(
            f"{resource_name} todavía no está vigente."
        )
