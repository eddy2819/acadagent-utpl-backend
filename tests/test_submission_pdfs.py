"""Contratos HTTP y prueba opcional contra PostgreSQL y MinIO de Docker."""

import os
from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from sqlalchemy import func, select

from src.enums import SubmissionStatus
from src.main import app
from src.models import AuditEvent, Submission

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
