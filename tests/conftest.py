"""Contratos HTTP y prueba opcional contra PostgreSQL y MinIO de Docker."""

from datetime import date
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateIndex, CreateTable

from src.config import get_settings
from src.db.base import Base
from src.db.session import get_engine, get_session
from src.integrations.minio_client import get_minio_client
from src.main import app
from src.models import AcademicProgram, CaseFile, StudyPlan, User
from src.services.auth.security import create_access_token
from src.services.documents import service as storage


@pytest.fixture
def pdf_environment(monkeypatch):
    """SQL temporal de sesión y bucket aleatorio, nunca el bucket de la aplicación."""
    client = get_minio_client()
    bucket = "test-acadagent-" + uuid4().hex
    settings = get_settings().model_copy(update={"minio_bucket": bucket})
    monkeypatch.setattr(storage, "get_settings", lambda: settings)
    client.make_bucket(bucket)
    try:
        with get_engine().connect() as conn:
            conn.exec_driver_sql("SET LOCAL search_path = pg_temp, pg_catalog")
            for table in Base.metadata.sorted_tables:
                ddl = str(CreateTable(table).compile(dialect=conn.dialect))
                conn.exec_driver_sql(
                    ddl.replace("CREATE TABLE ", "CREATE TEMP TABLE ", 1)
                )
                for idx in table.indexes:
                    conn.exec_driver_sql(
                        str(CreateIndex(idx).compile(dialect=conn.dialect))
                    )
            assert conn.scalar(text("select current_schema()")).startswith("pg_temp_")
            user, stranger, plan, case, other = [uuid4() for _ in range(5)]
            for uid in (user, stranger):
                conn.execute(
                    User.__table__.insert().values(
                        id=uid, email=f"{uid}@example.org", password_hash="test-only"
                    )
                )
            program_id = uuid4()
            conn.execute(
                AcademicProgram.__table__.insert().values(
                    id=program_id, code="TI", name="TI"
                )
            )
            conn.execute(
                StudyPlan.__table__.insert().values(
                    id=plan,
                    program_id=program_id,
                    version="1",
                    valid_from=date(2026, 1, 1),
                )
            )
            for cid in (case, other):
                conn.execute(
                    CaseFile.__table__.insert().values(
                        id=cid,
                        applicant_id=user,
                        target_study_plan_id=plan,
                        process_type="proposal_validation",
                    )
                )

            def isolated_session():
                with Session(conn, join_transaction_mode="create_savepoint") as session:
                    yield session

            monkeypatch.setitem(app.dependency_overrides, get_session, isolated_session)
            with TestClient(
                app, headers={"Authorization": "Bearer " + create_access_token(user)}
            ) as http:
                yield (
                    http,
                    conn,
                    case,
                    other,
                    {"Authorization": "Bearer " + create_access_token(stranger)},
                )
            conn.rollback()
    finally:
        # Solo se limpia el bucket creado específicamente por esta prueba.
        for obj in client.list_objects(bucket, recursive=True):
            client.remove_object(bucket, obj.object_name)
        client.remove_bucket(bucket)
