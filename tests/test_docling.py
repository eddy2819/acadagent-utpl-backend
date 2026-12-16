import os
from hashlib import sha256
from io import BytesIO
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from sqlalchemy import select

from src.api.v1.routers import documents
from src.integrations.minio_client import get_minio_client, put_pdf
from src.main import app
from src.models.document_version import DocumentVersion
from src.tools import extract_pdf as tool


def sample_pdf():
    writer = PdfWriter()
    page = writer.add_blank_page(width=400, height=300)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 14 Tf 30 220 Td (Propuesta TIC UTPL) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    writer.add_blank_page(width=400, height=300)
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


@pytest.mark.parametrize("action", ["verify", "extract"])
def test_requires_login(action):
    with TestClient(app) as client:
        assert (
            client.post(f"/api/v1/document-versions/{uuid4()}/{action}").status_code
            == 401
        )


def test_timeout_releases_worker(monkeypatch):
    def timeout(*args, **kwargs):
        raise tool.subprocess.TimeoutExpired("docling", 60)

    monkeypatch.setattr(tool.subprocess, "run", timeout)
    monkeypatch.setattr(tool, "version", lambda name: "test")
    for _ in range(2):
        with pytest.raises(tool.ParserTimeout):
            tool.extract_pdf(b"x", 1)


@pytest.mark.skipif(os.getenv("ACADAGENT_TEST_MINIO") != "1", reason="Requiere Docker")
def test_docling_minio(pdf_environment, monkeypatch):
    http, conn, case, _, stranger = pdf_environment
    pdf = sample_pdf()
    upload = http.post(
        f"/api/v1/case-files/{case}/documents",
        data={"title": "Prueba", "document_type": "tic_proposal"},
        files={"file": ("prueba.pdf", pdf, "application/pdf")},
    )
    assert upload.status_code == 201, upload.text
    vid = upload.json()["id"]
    url = f"/api/v1/document-versions/{vid}"
    for action in ["/verify", "/extract"]:
        assert http.post(url + action, headers=stranger).status_code == 404
        result = http.post(url + action)
        assert result.status_code == 200, result.text
        assert result.headers["cache-control"] == "no-store"
        data = result.json()
        assert data["verified"] and data["sha256"] == sha256(pdf).hexdigest()
        assert data["size_bytes"] == len(pdf)
        assert not {"bucket", "object_key"} & data.keys()
    assert data["engine"] == "docling-parse"
    assert data["page_count"] == 2 and data["pages_without_text"] == [2]
    assert "Propuesta TIC UTPL" in data["pages"][0]["text"]
    bucket, key = conn.execute(
        select(DocumentVersion.bucket, DocumentVersion.object_key).where(
            DocumentVersion.id == UUID(vid)
        )
    ).one()
    assert bucket.startswith("test-acadagent-")
    monkeypatch.setattr(
        documents,
        "extract_pdf",
        lambda *_: pytest.fail("No procesar contenido alterado"),
    )
    for modified in (pdf[:-1] + b"!", pdf[:-5]):
        put_pdf(bucket, key, modified)
        for action in ["/verify", "/extract"]:
            result = http.post(url + action)
            assert result.status_code == 503
            assert result.json()["code"] == "document_integrity_failed"
        assert http.get(url + "/download").status_code == 503
    get_minio_client().remove_object(bucket, key)
    assert http.post(url + "/extract").json()["code"] == "stored_object_missing"
