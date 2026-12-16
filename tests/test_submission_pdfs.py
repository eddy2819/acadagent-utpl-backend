"""Contratos HTTP y prueba opcional contra PostgreSQL y MinIO de Docker."""

import os
from datetime import UTC, date, datetime
from hashlib import sha256
from io import BytesIO
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateIndex, CreateTable

from src.config import get_settings
from src.db.base import Base
from src.db.session import get_engine, get_session
from src.enums import SubmissionStatus
from src.integrations.minio_client import get_minio_client
from src.main import app
from src.models import AuditEvent, CaseFile, StudyPlan, Submission, User
from src.services.auth.security import create_access_token
from src.services.documents import service as storage

API = "/api/v1"


@pytest.mark.parametrize(
    "method,path",
    [
        ("POST", "case-files/{id}/submissions"),
        ("GET", "case-files/{id}/submissions"),
        ("GET", "submissions/{id}"),
        ("GET", "submissions/{id}/documents"),
        ("POST", "submissions/{id}/documents"),
        ("POST", "submissions/{id}/pdfs"),
        ("DELETE", "submissions/{id}/documents/{id}"),
        ("GET", "document-versions/{id}"),
    ],
)
def test_private_pdf_endpoints(method, path):
    with TestClient(app) as client:
        result = client.request(method, API + "/" + path.format(id=uuid4()))
        assert result.status_code == 401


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
            conn.execute(
                StudyPlan.__table__.insert().values(
                    id=plan,
                    program_code="TI",
                    program_name="TI",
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


@pytest.mark.skipif(
    os.getenv("ACADAGENT_TEST_MINIO") != "1",
    reason="Requiere PostgreSQL y MinIO de pruebas",
)
def test_pdf_round_trip(pdf_environment):
    http, conn, case, other, stranger = pdf_environment
    drafts = f"{API}/case-files/{case}/submissions"
    result = http.post(drafts)
    assert result.status_code == 201, result.text
    sid = result.json()["id"]
    assert http.post(drafts).status_code == 409
    assert http.get(drafts).json()[0]["id"] == sid
    base = f"{API}/submissions/{sid}"
    assert http.get(base).json()["review_status"] == "draft"
    assert http.get(base, headers=stranger).status_code == 404
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=400)
    stream = BytesIO()
    writer.write(stream)
    pdf = stream.getvalue()
    fields = {"title": "Resumen TIC", "document_type": "tic_proposal"}

    def upload(content, headers=None):
        return http.post(
            base + "/pdfs",
            data=fields,
            headers=headers,
            files={"file": ("test.pdf", content, "application/pdf")},
        )

    assert upload(b"not a PDF").status_code == 422
    assert upload(pdf, stranger).status_code == 404
    response = upload(pdf)
    assert response.status_code == 201, response.text
    version = response.json()
    vid = version["id"]
    assert not {"bucket", "object_key"} & set(version)
    assert version["sha256"] == sha256(pdf).hexdigest()
    url = f"{API}/document-versions/{vid}"
    assert http.get(url).json() == version
    assert http.get(url, headers=stranger).status_code == 404
    assert http.get(url + "/download", headers=stranger).status_code == 404
    download = http.get(url + "/download")
    assert download.content == pdf
    assert download.headers["cache-control"] == "no-store"
    links = base + "/documents"
    assert http.get(links).json()[0]["version"] == version
    assert http.get(links, headers=stranger).status_code == 404
    other_sid = http.post(f"{API}/case-files/{other}/submissions").json()["id"]
    payload = {"document_version_id": vid}
    assert (
        http.post(f"{API}/submissions/{other_sid}/documents", json=payload).status_code
        == 404
    )
    assert http.post(links, json=payload).status_code == 409
    second = http.post(
        f"{API}/documents/{version['document_id']}/versions",
        files={"file": ("v2.pdf", pdf, "application/pdf")},
    )
    assert second.status_code == 201
    assert second.json()["version_number"] == 2
    assert (
        http.post(links, json={"document_version_id": second.json()["id"]}).status_code
        == 409
    )
    assert http.delete(links + "/" + vid, headers=stranger).status_code == 404
    assert http.delete(links + "/" + vid).status_code == 204
    assert http.get(links).json() == []
    assert http.get(url + "/download").content == pdf
    assert http.post(links, json=payload).status_code == 201
    conn.execute(
        Submission.__table__.update()
        .where(Submission.case_file_id == case)
        .values(
            review_status=SubmissionStatus.SUBMITTED, submitted_at=datetime.now(UTC)
        )
    )
    assert http.delete(links + "/" + vid).status_code == 409
    assert upload(pdf).status_code == 409
    assert (
        conn.scalar(
            select(func.count())
            .select_from(AuditEvent)
            .where(AuditEvent.action == "document.uploaded")
        )
        == 2
    )
