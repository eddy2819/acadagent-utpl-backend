"""AI administration with session-local tables and no network model clients."""

from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateTable

from src.api.dependencies import get_current_user
from src.db.session import get_engine, get_session
from src.main import app
from src.models import AuditEvent, User
from src.models.agent_profile import AgentProfile
from src.models.ai_configuration import AIConfiguration
from src.models.ai_policy import AIPolicy
from src.models.ai_template import AITemplate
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
            ddl = str(CreateTable(model.__table__).compile(dialect=connection.dialect))
            connection.exec_driver_sql(
                ddl.replace("CREATE TABLE ", "CREATE TEMP TABLE ", 1)
            )
        assert (
            connection.exec_driver_sql("SELECT current_schema()")
            .scalar()
            .startswith("pg_temp_")
        )
        connection.execute(
            User.__table__.insert().values(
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


def test_seed_and_versions(catalog):
    client, db = catalog
    with db.begin():
        assert list(initialize_ai_configuration(db).values()) == ["created"] * 5
        assert list(initialize_ai_configuration(db).values()) == ["preserved"] * 5
    rows = client.get(ROOT + "/configurations").json()
    assert len(rows) == 5 and all(row["published_at"] is None for row in rows)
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
    assert len(audit) == 7
    assert sum(e["action"] == "ai.configuration.published" for e in audit) == 1
    assert "parameters" not in str(audit)
    assert client.get(ROOT + "/configurations/" + str(uuid4())).status_code == 404


def test_rollback(catalog):
    _, db = catalog
    with pytest.raises(RuntimeError), db.begin():
        initialize_ai_configuration(db)
        raise RuntimeError
    for model in (AIConfiguration, AuditEvent):
        assert db.scalar(select(func.count()).select_from(model)) == 0


def test_profiles_and_integrity(catalog, tmp_path, monkeypatch):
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
    assert len(client.get(ROOT + "/audit").json()) == 10
