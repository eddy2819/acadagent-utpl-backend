"""Only publish unchanged local defaults. Custom drafts require an explicit admin choice."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.ai.configuration.defaults import get_ai_default_factory
from src.ai.configuration.validators import LOCAL_ONLY_ROLES
from src.models.ai_configuration import AIConfiguration
from src.schemas.ai_ollama import OllamaVerificationReport
from src.services.ai.common import lock_resource
from src.services.ai.configuration_service import AIConfigurationService
from src.services.ai.provider_verification import verify_local


def publish_local_defaults(
    db: Session, report: OllamaVerificationReport
) -> dict[str, str]:
    service = AIConfigurationService(db)
    defaults = get_ai_default_factory().build_all()
    result = {}
    for code in sorted(LOCAL_ONLY_ROLES):
        lock_resource(db, f"ai_configurations:{code.value}")
        rows = db.scalars(
            select(AIConfiguration)
            .where(AIConfiguration.code == code.value)
            .with_for_update()
        ).all()
        if (
            len(rows) != 1
            or rows[0].version != 1
            or service.to_runtime(rows[0]) != defaults[code]
        ):
            result[code.value] = "manual_review"
            continue
        row = rows[0]
        check = verify_local(defaults[code], report)
        if row.published_at:
            result[code.value] = (
                "preserved"
                if (row.verification or {}).get("model_digest") == check.model_digest
                else "manual_review"
            )
            continue
        service.publish(row.id, verification=check)
        result[code.value] = "published"
    return result
