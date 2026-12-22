"""AI administration with session-local tables and no network model clients."""

from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import Any, cast
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, insert, select
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateTable

from src.api.dependencies import get_current_user
from src.db.session import get_engine, get_session
from src.enums import AIConfigurationCode
from src.main import app
from src.models import AuditEvent, User
from src.models.agent_profile import AgentProfile
from src.models.ai_configuration import AIConfiguration
from src.models.ai_policy import AIPolicy
from src.models.ai_template import AITemplate
from src.models.model_call import ModelCall
from src.models.routing_decision import RoutingDecision
from src.services.ai import template_service
from src.services.ai.initialization_service import initialize_ai_configuration

ROOT = "/api/v1/ai"


@pytest.fixture
def admin(monkeypatch):
    actor = SimpleNamespace(
        id=uuid4(), is_active=True, roles=[SimpleNamespace(code="system_admin")]
    )
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: actor)
    return actor


@pytest.mark.parametrize("role", ["student", "secretary", "evaluator"])
def test_admin_only(admin, role):
    admin.roles[0].code = role
    with TestClient(app) as client:
        assert client.get(ROOT + "/providers").status_code == 403
        assert client.get(ROOT + "/supervision").status_code == 403
        assert client.get(ROOT + "/diagnostics/institutional").status_code == 403
        assert client.post(ROOT + "/diagnostics/institutional/verify").status_code == 403
        assert client.get(ROOT + "/diagnostics/ollama").status_code == 403
        assert client.post(ROOT + "/privacy/reviews", json={}).status_code == 403
        assert client.post(ROOT + "/policies", json={}).status_code == 403


@pytest.fixture
def catalog(admin, monkeypatch):
    with get_engine().connect() as connection, connection.begin():
        connection.exec_driver_sql("SET LOCAL search_path = pg_temp, pg_catalog")
        for model in (
            User,
            AuditEvent,
            AIConfiguration,
            AIPolicy,
            AITemplate,
            AgentProfile,
        ):
            ddl = str(CreateTable(cast(Any, model.__table__)).compile(dialect=connection.dialect))
            connection.exec_driver_sql(
                ddl.replace("CREATE TABLE ", "CREATE TEMP TABLE ", 1)
            )
        assert (
            connection.exec_driver_sql("SELECT current_schema()")
            .scalar_one()
            .startswith("pg_temp_")
        )
        connection.execute(
            insert(User).values(
                id=admin.id, email="admin@example.org", password_hash="test"
            )
        )

        def session():
            with Session(connection, join_transaction_mode="create_savepoint") as db:
                yield db

        monkeypatch.setitem(app.dependency_overrides, get_session, session)
        with (
            TestClient(app) as client,
            Session(connection, join_transaction_mode="create_savepoint") as db,
        ):
            yield client, db
        connection.rollback()


def simulated_metadata(runtime):
    from src.schemas.ai_configuration import ProviderVerification
    from src.services.ai.common import utc_now
    from src.services.ai.provider_verification import runtime_fingerprint

    return ProviderVerification(
        provider=runtime.provider,
        model=runtime.model,
        checked_at=utc_now(),
        fingerprint=runtime_fingerprint(runtime),
        model_digest="synthetic" if runtime.provider == "ollama" else None,
    )


@pytest.fixture
def verified_models(monkeypatch):
    from src.ai.configuration.registry import AIProviderRegistry

    async def verify_google(config, client):
        return simulated_metadata(config)

    monkeypatch.setattr(
        AIProviderRegistry,
        "require_enabled",
        lambda self, provider: self.get_provider(provider),
    )
    monkeypatch.setattr("src.api.v1.routers.ai.verify_google", verify_google)


def test_disabled_publication(catalog, monkeypatch):
    from src.ai.configuration.registry import AIProviderRegistry
    from src.enums import AIProviderStatus

    monkeypatch.setattr(
        AIProviderRegistry,
        "get_status",
        lambda self, provider: AIProviderStatus.DISABLED,
    )
    client, db = catalog
    assert set(client.post(ROOT + "/configurations/initialize").json().values()) == {
        "created"
    }
    assert set(client.post(ROOT + "/configurations/initialize").json().values()) == {
        "preserved"
    }
    for row in client.get(ROOT + "/configurations").json():
        url = ROOT + "/configurations/" + row["id"]
        assert client.post(url + "/verify").status_code == 422
        assert client.post(url + "/publish").status_code == 422
    assert all(row.published_at is None for row in db.scalars(select(AIConfiguration)))


def test_seed_and_versions(catalog, verified_models):
    client, db = catalog
    codes = {code.value for code in AIConfigurationCode}
    with db.begin():
        assert initialize_ai_configuration(db) == dict.fromkeys(codes, "created")
        assert initialize_ai_configuration(db) == dict.fromkeys(codes, "preserved")
    rows = client.get(ROOT + "/configurations").json()
    assert {row["code"] for row in rows} == codes
    assert all(row["published_at"] is None for row in rows)
    config = next(row for row in rows if row["code"] == "TIC_VALIDATION")
    path = ROOT + "/configurations/" + config["id"]
    for _ in range(2):
        assert client.post(path + "/publish").status_code == 200
    data = {
        key: config[key]
        for key in (
            "model",
            "model_version",
            "provider",
            "parameters",
            "timeout_ms",
            "max_retries",
        )
    }
    response = client.post(path + "/versions", json=data)
    assert response.status_code == 201 and response.json()["version"] == 2
    data["parameters"]["api_key"] = "sensitive"
    response = client.post(path + "/versions", json=data)
    assert response.status_code == 422 and "sensitive" not in response.text
    assert len(client.get(path + "/history").json()) == 2
    with db.begin():
        assert set(initialize_ai_configuration(db).values()) == {"preserved"}
    audit = client.get(ROOT + "/audit").json()
    assert len(audit) == len(codes) + 2  # New version and publication.
    assert sum(e["action"] == "ai.configuration.published" for e in audit) == 1
    assert "parameters" not in str(audit)
    assert client.get(ROOT + "/configurations/" + str(uuid4())).status_code == 404


def test_published_node_catalog(catalog, verified_models):
    from src.ai.configuration.agent_mapping import AGENT_NODES
    from src.ai.configuration.resolver import AIConfigurationResolver
    from src.ai.configuration.runtime import get_ai_runtime
    from src.ai.exceptions import AIConfigurationNotFoundError
    from src.enums import AIAgent, AINode
    from src.services.ai.configuration_service import AIConfigurationService

    _, db = catalog
    runtime = get_ai_runtime()
    resolver = AIConfigurationResolver(db)
    service = AIConfigurationService(db)
    with db.begin():
        initialize_ai_configuration(db)
        with pytest.raises(AIConfigurationNotFoundError):
            resolver.published_for_node(
                AIAgent.ORCHESTRATOR, AINode.REVIEW_FINAL_REPORT, require_enabled=False
            )
        for row in db.scalars(select(AIConfiguration)).all():
            service.publish(
                row.id, verification=simulated_metadata(service.to_runtime(row))
            )

    pairs = [(agent, node) for agent, nodes in AGENT_NODES.items() for node in nodes]
    pairs.append((AIAgent.ORCHESTRATOR, AINode.GENERATE_EMBEDDINGS))
    resolved = set()
    for agent, node in pairs:
        published = resolver.published_for_node(agent, node, require_enabled=False)
        assert published is not None
        assert published == runtime.default_for_node(agent, node)
        resolved.add(published.code)
    assert resolved == set(AIConfigurationCode)
    assert (
        resolver.published_for_node(AIAgent.ORCHESTRATOR, AINode.HUMAN_REVIEW) is None
    )


def test_rollback(catalog):
    _, db = catalog
    with pytest.raises(RuntimeError), db.begin():
        initialize_ai_configuration(db)
        raise RuntimeError
    for model in (AIConfiguration, AuditEvent):
        assert db.scalar(select(func.count()).select_from(model)) == 0


def test_profiles_and_integrity(catalog, tmp_path, monkeypatch,verified_models):
    client, db = catalog
    monkeypatch.setattr(template_service, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(template_service, "PROMPTS_ROOT", tmp_path)
    prompt = tmp_path / "example.md"
    prompt.write_text("Instrucciones de prueba", encoding="utf-8")
    with db.begin():
        initialize_ai_configuration(db)
    assert set(client.get(ROOT + "/status").json()["configurations"].values()) == {
        "draft"
    }
    config = client.get(ROOT + "/configurations?code=TIC_VALIDATION").json()[0]
    template = {
        "code": "TIC_EXAMPLE",
        "git_path": "example.md",
        "git_commit": "a" * 40,
        "input_schema": {"type": "object"},
        "output_schema": {"type": "object"},
    }
    response = client.post(ROOT + "/templates", json=template)
    assert response.status_code == 201
    uid = response.json()["id"]
    profile = {
        "agent": "proposal_validation",
        "node": "individual_evaluation",
        "workflow_version": client.get(ROOT + "/status").json()["workflow_version"],
        "token_limit": 100,
        "configuration_id": config["id"],
        "template_id": uid,
    }
    assert client.post(ROOT + "/profiles", json=profile).status_code == 422
    assert (
        client.post(ROOT + "/configurations/" + config["id"] + "/publish").status_code
        == 200
    )
    assert client.post(ROOT + "/templates/" + uid + "/publish").status_code == 200
    assert client.post(ROOT + "/profiles", json=profile).status_code == 201
    policy = {
        "process_type": "proposal_validation",
        "allow_cloud": False,
        "allowed_fields": ["proposals"],
        "filter_version": "1",
    }
    assert client.post(ROOT + "/policies", json=policy).status_code == 201
    assert (
        client.get(ROOT + "/policies/current?process_type=proposal_validation").json()[
            "version"
        ]
        == 1
    )
    key = "proposal_validation/individual_evaluation"
    assert client.get(ROOT + "/status").json()["profiles"][key] == "valid"
    prompt.write_text("changed", encoding="utf-8")
    report = client.get(ROOT + "/status").json()
    assert report["profiles"][key] == "invalid"
    assert report["templates"]["TIC_EXAMPLE"] == "invalid"
    assert len(client.get(ROOT + "/audit").json()) == len(AIConfigurationCode) + 5


@pytest.fixture
def diagnostics_catalog(catalog):
    client, db = catalog

    with db.begin():
        connection = db.connection()

        connection.exec_driver_sql(
            """
            CREATE TEMP TABLE routing_decisions (
                id UUID PRIMARY KEY,
                step_id UUID NOT NULL,
                agent_profile_id UUID NOT NULL,
                policy_id UUID NOT NULL,
                attempt INTEGER NOT NULL,
                destination TEXT NOT NULL,
                decision TEXT NOT NULL,
                reason_code TEXT NOT NULL,
                anonymized BOOLEAN NOT NULL,
                decided_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                execution_id UUID NOT NULL,
                node TEXT NOT NULL
            )
            """
        )

        connection.exec_driver_sql(
            """
            CREATE TEMP TABLE model_calls (
                id UUID PRIMARY KEY,
                routing_decision_id UUID NOT NULL,
                decision TEXT NOT NULL,
                status TEXT NOT NULL,
                latency_ms INTEGER,
                input_tokens INTEGER,
                output_tokens INTEGER,
                parameters JSONB,
                seed BIGINT,
                hmac_key_id TEXT,
                output_valid BOOLEAN,
                error_code TEXT,
                estimated_cost NUMERIC(14, 6),
                currency TEXT,
                tariff_version TEXT,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                temperature NUMERIC
            )
            """
        )

        decision_id = uuid4()

        db.add(
            RoutingDecision(
                id=decision_id,
                step_id=uuid4(),
                execution_id=uuid4(),
                agent_profile_id=uuid4(),
                policy_id=uuid4(),
                attempt=1,
                destination="cloud",
                decision="allow",
                reason_code="authorized",
                anonymized=True,
                node="individual_evaluation",
            )
        )

        db.flush()

        db.add(
            ModelCall(
                id=uuid4(),
                routing_decision_id=decision_id,
                decision="allow",
                status="succeeded",
                latency_ms=1250,
                input_tokens=1000,
                output_tokens=500,
                estimated_cost=Decimal("0.002865"),
                currency="USD",
                tariff_version="test-v1",
                output_valid=True,
                created_at=datetime.now(UTC),
                parameters={
                    "provider": "google",
                    "model": "gemini-3.8-flash",
                    "attempts": 1,
                    "reasoning_tokens": 100,
                    "cached_tokens": 200,
                    "total_tokens": 1600,
                    "private_metadata": "must-not-be-exposed",
                },
            )
        )

    yield client, db


@pytest.mark.parametrize(
    "endpoint",
    [
        "/diagnostics/runtime",
        "/diagnostics/usage",
        "/diagnostics/models",
        "/diagnostics/calls",
    ],
)
def test_diagnostics_require_admin(
    admin,
    endpoint,
):
    admin.roles[0].code = "student"

    with TestClient(app) as client:
        response = client.get(
            ROOT + endpoint
        )

    assert response.status_code == 403


def test_runtime_diagnostics(catalog):
    client, _ = catalog

    response = client.get(
        ROOT + "/diagnostics/runtime"
    )

    assert response.status_code == 200

    data = response.json()

    assert "ai_enabled" in data

    assert "gemini_registered" in data

    assert "concurrency_limit" in data

    assert "gemini_api_key" not in data

    assert "api_key" not in data


def test_usage_diagnostics(diagnostics_catalog):
    client, _ = diagnostics_catalog

    response = client.get(
        ROOT + "/diagnostics/usage",
        params={"days": 7},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_calls"] == 1

    assert data["successful_calls"] == 1

    assert data["input_tokens"] == 1000

    assert data["output_tokens"] == 500

    assert data["average_latency_ms"] == 1250

    assert data["success_rate"] == 100

    assert Decimal(
        data["estimated_cost_usd"]
    ) == Decimal("0.002865")


def test_model_diagnostics(diagnostics_catalog):
    client, _ = diagnostics_catalog

    response = client.get(
        ROOT + "/diagnostics/models"
    )

    assert response.status_code == 200

    models = response.json()

    assert len(models) == 1

    assert models[0]["provider"] == "google"

    assert models[0]["model"] == "gemini-3.8-flash"

    assert models[0]["total_calls"] == 1


def test_call_history(diagnostics_catalog):
    client, _ = diagnostics_catalog

    response = client.get(
        ROOT + "/diagnostics/calls"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1

    assert len(data["items"]) == 1

    item = data["items"][0]

    assert item["status"] == "succeeded"

    assert item["reasoning_tokens"] == 100

    assert item["cached_tokens"] == 200

    assert item["total_tokens"] == 1600

    assert "parameters" not in item

    assert "must-not-be-exposed" not in response.text


def test_call_history_filter(diagnostics_catalog):
    client, _ = diagnostics_catalog

    response = client.get(
        ROOT + "/diagnostics/calls",
        params={
            "status": "failed"
        },
    )

    assert response.status_code == 200

    assert response.json()["total"] == 0


def test_invalid_diagnostic_period(catalog):
    client, _ = catalog

    response = client.get(
        ROOT + "/diagnostics/usage",
        params={
            "days": 0
        },
    )

    assert response.status_code == 422


def test_local_review_workflow(catalog, monkeypatch):
    import json
    from importlib import import_module

    import httpx
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy.orm import sessionmaker

    from src.ai.configuration.privacy import POLICY_CODES, PRIVACY_FILTER_VERSION
    from src.config import get_settings
    from src.enums import AIProcessType
    from src.integrations.ollama_client import OllamaClient
    from src.services.ai.privacy_reviews import DatabaseApprovalRegistry

    client, db = catalog
    migration = import_module("migrations.versions.b72a901e4c32_privacy_reviews")
    connection = db.get_bind()
    assert (
        connection.exec_driver_sql("SELECT current_schema()")
        .scalar_one()
        .startswith("pg_temp_")
    )
    with Operations.context(MigrationContext.configure(connection)):
        migration.upgrade()
    process = AIProcessType.COURSE_EQUIVALENCY
    policy_id = uuid4()
    with db.begin():
        db.add(
            AIPolicy(
                id=policy_id,
                code=POLICY_CODES[process].value,
                process_type=process.value,
                version=1,
                allow_cloud=True,
                allowed_fields=["source_syllabus"],
                filter_version=PRIVACY_FILTER_VERSION,
                approved_at=datetime.now(UTC),
            )
        )
    settings = get_settings().model_copy(
        update=dict(
            ai_enabled=True,
            ai_local_enabled=True,
            ollama_verify_models=False,
            ai_track_usage=True,
        )
    )
    monkeypatch.setattr("src.services.ai.policy_service.get_settings", lambda: settings)
    monkeypatch.setattr("src.api.v1.routers.ai.get_settings", lambda: settings)
    flags = dict.fromkeys(
        ("person", "identifier", "contact", "location", "health", "secret", "other"), False
    )

    def handler(request):
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "1.0"})
        if request.url.path == "/api/ps":
            return httpx.Response(200, json={"models": []})
        assert request.url.path == "/api/chat"
        assert b"private@example.org" not in request.content
        return httpx.Response(
            200,
            json=dict(
                model=settings.ollama_chat_model,
                done=True,
                done_reason="stop",
                message=dict(
                    role="assistant", content=json.dumps(flags)
                ),
                eval_count=3,
            ),
        )

    local = OllamaClient(settings, transport=httpx.MockTransport(handler))
    monkeypatch.setattr(app.state, "ollama_client", local)
    path = ROOT + "/privacy/reviews"
    data = {
        "process_type": process.value,
        "fields": {"source_syllabus": "Redes private@example.org"},
    }
    result = client.post(path, json=data)
    assert result.status_code == 200, result.text
    assert result.headers["cache-control"] == "no-store"
    body = result.json()
    assert body["fields"] == {"source_syllabus": "Redes [CORREO_OMITIDO]"}
    url = path + "/" + body["review"]["id"]
    decision = url + "/decision"
    approval = {"action": "approve", "version": 1}
    registry = DatabaseApprovalRegistry(
        sessionmaker(bind=db.get_bind(), join_transaction_mode="create_savepoint")
    )
    params = dict(
        process_type=process,
        fields=body["fields"],
        filter_version=PRIVACY_FILTER_VERSION,
        policy_id=policy_id,
    )
    assert not registry.is_approved(**params)
    assert client.post(decision, json=approval).json()["status"] == "approved"
    assert client.get(url).json()["status"] == "approved"
    assert registry.is_approved(**params)
    assert not registry.is_approved(
        **(params | {"fields": {"source_syllabus": "Otro"}})
    )
    assert not registry.is_approved(**(params | {"policy_id": uuid4()}))
    assert client.post(decision, json=approval).status_code == 409
    assert (
        client.post(decision, json={"action": "revoke", "version": 2}).status_code
        == 200
    )
    assert not registry.is_approved(**params)
    flags["person"] = True
    blocked = client.post(path, json=data).json()
    assert blocked["fields"] is None
    assert blocked["review"]["status"] == "blocked"
    assert (
        client.post(decision, json={"action": "approve", "version": 4}).status_code
        == 409
    )
    report = client.get(ROOT + "/diagnostics/ollama")
    assert report.status_code == 200
    assert report.json()["worker_http_metrics"]["chat"]["output_tokens"] == 6
    assert "Redes" not in report.text
    client.portal.call(local.aclose)
    with Operations.context(MigrationContext.configure(connection)):
        migration.downgrade()


INSTITUTIONAL = ROOT + "/diagnostics/institutional"


def test_supervision_and_missing_catalog(catalog):
    client, _ = catalog
    config = client.get(ROOT + "/supervision").json()
    assert config["governance"]["require_human_review"]
    assert config["roles"]["review_agent_output"] == "ORCHESTRATOR_REVIEW"
    assert config["roles"]["review_final_report"] == "ORCHESTRATOR_FINAL_REVIEW"
    assert "human_review" in config["controls"]
    assert "human_review" not in config["roles"]
    assert "workload" in config["criteria"]["course_equivalency"]["compare_syllabi"]
    report = client.get(INSTITUTIONAL).json()
    assert not report["catalog_consistent"] and not report["ready_for_execution"]
    assert all(role["issues"] == ["missing"] for role in report["roles"].values())
    assert (
        "policy:missing_or_expired" in report["process_blockers"]["proposal_validation"]
    )


def test_draft_and_audit_integrity(catalog):
    from sqlalchemy import delete

    client, db = catalog
    with db.begin():
        initialize_ai_configuration(db)
    report = client.get(INSTITUTIONAL).json()
    assert report["versions_checked"] == 7 and report["catalog_consistent"]
    assert not report["live_requested"] and not report["ready_for_execution"]
    assert all("unpublished" in role["issues"] for role in report["roles"].values())
    with db.begin():
        uid = db.scalar(
            select(AIConfiguration.id).where(
                AIConfiguration.code == "ORCHESTRATOR_REVIEW"
            )
        )
        db.execute(delete(AuditEvent).where(AuditEvent.entity_id == uid))
    damaged = client.get(INSTITUTIONAL).json()
    assert damaged["history_issues"] == ["ORCHESTRATOR_REVIEW:v1:audit_mismatch"]
    assert not damaged["catalog_consistent"]


def test_live_checks_are_explicit_and_isolated(catalog, verified_models, monkeypatch):
    from unittest.mock import AsyncMock

    from src.ai.configuration.registry import AIProviderRegistry
    from src.ai.exceptions import AIProviderResponseError
    from src.enums import AIProviderStatus
    from src.schemas.ai_ollama import OllamaVerificationReport
    from src.services.ai.configuration_service import AIConfigurationService
    from src.services.ai.ollama_service import OllamaService

    client, db = catalog
    monkeypatch.setattr(
        AIProviderRegistry,
        "get_status",
        lambda self, provider: AIProviderStatus.CONFIGURED,
    )
    with db.begin():
        initialize_ai_configuration(db)
        service = AIConfigurationService(db)
        for row in db.scalars(select(AIConfiguration)).all():
            service.publish(
                row.id, verification=simulated_metadata(service.to_runtime(row))
            )

    now = datetime.now(UTC)
    result = OllamaVerificationReport.model_validate(
        {
            "status": "ready",
            "ready": True,
            "checked_at": now,
            "health": {
                "enabled": True,
                "available": True,
                "configured": True,
                "status": "available",
                "checked_at": now,
            },
            "models": [
                {
                    "role": role,
                    "expected_model": model,
                    "installed": True,
                    "required": True,
                    "compatible": True,
                    "digest": digest,
                }
                for role, model, digest in [
                    ("document_extraction", "qwen3:4b", "synthetic"),
                    ("embeddings", "qwen3-embedding:0.6b", "changed"),
                ]
            ],
        }
    )
    local = AsyncMock(return_value=result)
    google = AsyncMock(side_effect=AIProviderResponseError("private provider error"))
    monkeypatch.setattr(OllamaService, "verify_models", local)
    monkeypatch.setattr(app.state.gemini_client, "verify_model", google)
    assert client.get(INSTITUTIONAL).status_code == 200
    local.assert_not_awaited()
    google.assert_not_awaited()
    response = client.post(INSTITUTIONAL + "/verify")
    assert response.status_code == 200
    report = response.json()
    assert report["roles"]["EMBEDDINGS"]["live"] == "changed"
    assert report["roles"]["DOCUMENT_EXTRACTION"]["live"] == "verified"
    assert report["roles"]["ORCHESTRATOR_REVIEW"]["live"] == "error"
    assert "private provider error" not in response.text
    assert "parameters" not in response.text
    assert not report["ready_for_execution"]
    local.assert_awaited_once()
    assert google.await_count == 2
    monkeypatch.setattr(
        AIProviderRegistry,
        "get_status",
        lambda self, provider: AIProviderStatus.DISABLED,
    )
    disabled = client.post(INSTITUTIONAL + "/verify").json()
    assert all(role["live"] == "disabled" for role in disabled["roles"].values())
    local.assert_awaited_once()
    assert google.await_count == 2


def test_verification_tampering_is_detected(catalog, verified_models):
    from src.services.ai.configuration_service import AIConfigurationService

    client, db = catalog
    with db.begin():
        initialize_ai_configuration(db)
        service = AIConfigurationService(db)
        row = db.scalar(
            select(AIConfiguration).where(AIConfiguration.code == "EMBEDDINGS")
        )
        service.publish(
            row.id, verification=simulated_metadata(service.to_runtime(row))
        )
        # The test-only temporary tables intentionally omit the immutability trigger.
        row.verification = {**row.verification, "fingerprint": "0" * 64}
    report = client.get(INSTITUTIONAL).json()
    assert not report["catalog_consistent"]
    assert "invalid_verification" in report["roles"]["EMBEDDINGS"]["issues"]
