"""Create missing defaults without publishing or replacing administrator choices."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.ai.configuration.defaults import get_ai_default_factory
from src.models.ai_configuration import AIConfiguration
from src.services.ai.common import lock_resource
from src.services.ai.configuration_service import AIConfigurationService


def initialize_ai_configuration(
    db: Session, *, actor_id: UUID | None = None
) -> dict[str, str]:
    factory = get_ai_default_factory()
    service = AIConfigurationService(db)
    results = {}
    for code, default in sorted(factory.build_all().items()):
        # Same transaction lock as create_version, including the first ever insert.
        lock_resource(db, f"ai_configurations:{code.value}")
        existing = db.scalar(
            select(AIConfiguration.id)
            .where(AIConfiguration.code == code.value)
            .limit(1)
        )
        if existing is not None:
            results[code.value] = "preserved"
            continue
        service.create_version(factory.to_database_record(default), actor_id=actor_id)
        results[code.value] = "created"
    return results
