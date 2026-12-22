"""Migration round-trip and version pinning on isolated PostgreSQL tables."""

from importlib import import_module
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.ai.configuration.registry import AIProviderRegistry
from src.ai.configuration.resolver import AIConfigurationResolver
from src.ai.exceptions import AIConfigurationError
from src.db.session import get_engine
from src.enums import AIAgent, AIConfigurationCode, AINode
from src.models.agent_profile import AgentProfile
from src.models.ai_configuration import AIConfiguration
from src.models.execution import Execution
from src.schemas.ai_configuration import ProviderVerification
from src.services.ai.common import utc_now
from src.services.ai.configuration_service import AIConfigurationService
from src.services.ai.initialization_service import initialize_ai_configuration
from src.services.ai.provider_verification import runtime_fingerprint


def test_institutional_migration_and_execution_binding(monkeypatch):
    migration = import_module("migrations.versions.c84e37bf0521_institutional_ai")
    monkeypatch.setattr(
        AIProviderRegistry,
        "require_enabled",
        lambda self, provider: self.get_provider(provider),
    )
    with get_engine().connect() as connection:
        transaction = connection.begin()
        try:
            schema = "test_ai_" + uuid4().hex
            connection.exec_driver_sql(f"CREATE SCHEMA {schema}")
            connection.exec_driver_sql(f"SET LOCAL search_path={schema},pg_catalog")
            assert (
                connection.exec_driver_sql("SELECT current_schema()").scalar_one()
                == schema
            )
            for table in (
                "ai_configurations",
                "executions",
                "audit_events",
                "agent_profiles",
                "execution_profiles",
            ):
                connection.exec_driver_sql(
                    f"CREATE TABLE {table} (LIKE public.{table} INCLUDING DEFAULTS INCLUDING INDEXES)"
                )
            connection.exec_driver_sql(
                "ALTER TABLE ai_configurations DROP COLUMN IF EXISTS verification CASCADE"
            )
            for name in migration.CONSTRAINTS:
                connection.exec_driver_sql(
                    f"ALTER TABLE ai_configurations DROP CONSTRAINT IF EXISTS {name}"
                )
            context = MigrationContext.configure(connection)
            with Operations.context(context):
                migration.upgrade()
            with Session(connection, join_transaction_mode="create_savepoint") as db:
                assert set(initialize_ai_configuration(db).values()) == {"created"}
                service = AIConfigurationService(db)
                first = db.scalar(
                    select(AIConfiguration).where(AIConfiguration.code == "EMBEDDINGS")
                )

                def check(row):
                    return ProviderVerification(
                        provider=row.provider,
                        model=row.model,
                        checked_at=utc_now(),
                        fingerprint=runtime_fingerprint(service.to_runtime(row)),
                        model_digest="synthetic",
                    )

                with pytest.raises(AIConfigurationError):
                    service.publish(first.id)
                service.publish(first.id, verification=check(first))
                with pytest.raises(IntegrityError), db.begin_nested():
                    db.execute(
                        update(AIConfiguration)
                        .where(AIConfiguration.id == first.id)
                        .values(timeout_ms=1234)
                    )
                with pytest.raises(IntegrityError), db.begin_nested():
                    db.execute(
                        update(AIConfiguration)
                        .where(AIConfiguration.code == "TIC_VALIDATION")
                        .values(mode="local")
                    )
                execution = Execution(
                    id=uuid4(),
                    submission_id=uuid4(),
                    rule_version_id=uuid4(),
                    thread_id="local",
                    idempotency_key="local",
                    status="running",
                    workflow_version="1.0.0",
                    stage="summary",
                    process_type="course_equivalency",
                )
                db.add(execution)
                db.flush()
                resolver = AIConfigurationResolver(db)
                assert (
                    resolver.resolve_embeddings(execution_id=execution.id).version == 1
                )
                from src.ai.configuration.defaults import get_ai_default_factory

                factory = get_ai_default_factory()
                second = service.create_version(
                    factory.to_database_record(factory.embeddings())
                )
                with pytest.raises(AIConfigurationError):
                    service.publish(second.id, verification=check(first))
                service.publish(second.id, verification=check(second))
                assert service.current(AIConfigurationCode.EMBEDDINGS).version == 2
                assert (
                    resolver.resolve_embeddings(execution_id=execution.id).version == 1
                )
                assert resolver.resolve_embeddings().version == 2
                for node, role in (
                    (AINode.PLAN_EXECUTION, AIConfigurationCode.ORCHESTRATOR),
                    (
                        AINode.REVIEW_AGENT_OUTPUT,
                        AIConfigurationCode.ORCHESTRATOR_REVIEW,
                    ),
                    (
                        AINode.REVIEW_FINAL_REPORT,
                        AIConfigurationCode.ORCHESTRATOR_FINAL_REVIEW,
                    ),
                ):
                    config = db.scalar(
                        select(AIConfiguration).where(
                            AIConfiguration.code == role.value
                        )
                    )
                    service.publish(config.id, verification=check(config))
                    binding = dict(
                        execution_id=execution.id, agent=AIAgent.ORCHESTRATOR, node=node
                    )
                    for version in (1, 2):
                        db.add(
                            AgentProfile(
                                agent="orchestrator",
                                node=node.value,
                                version=version,
                                workflow_version=execution.workflow_version,
                                configuration_id=config.id,
                                template_id=uuid4(),
                                token_limit=100,
                            )
                        )
                        db.flush()
                        profile = resolver.profiles.bind_execution(**binding)
                        assert profile.version == 1
                        assert (
                            service.resolve_published(profile.configuration_id).code
                            == role
                        )
                db.commit()
            with Operations.context(context):
                migration.downgrade()
            assert (
                connection.exec_driver_sql(
                    "SELECT to_regclass('execution_embedding_configs')"
                ).scalar_one()
                is None
            )
        finally:
            transaction.rollback()
