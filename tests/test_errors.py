import json
import logging
from io import BytesIO, StringIO
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.dependencies import get_current_user
from src.core.constants import REQUEST_ID_HEADER
from src.core.exception_handlers import register_error_handlers
from src.core.exceptions import (
    DuplicateStudyPlanError,
    EmailAlreadyRegisteredError,
    InvalidCourseCycleError,
    RoleAssignmentForbiddenError,
    StorageUnavailableError,
    StudyPlanNotFoundError,
)
from src.core.logging import JsonFormatter, request_id
from src.db.session import get_session
from src.main import app
from src.tools.validate_document import read_and_validate_pdf


@pytest.fixture
def client():
    # No abrir conexiones ni cambiar datos en las pruebas de transporte.
    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_session] = lambda: None
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


def check_error(response, status, code):
    assert response.status_code == status
    body = response.json()
    assert set(body) == {"detail", "code", "request_id", "errors"}
    assert body["code"] == code
    assert body["detail"]
    assert body["request_id"] == response.headers[REQUEST_ID_HEADER]
    UUID(body["request_id"])
    return body


def test_http_headers_and_request_ids(client):
    first = client.get("/api/v1/auth/me")
    check_error(first, 401, "authentication_required")
    assert first.headers["www-authenticate"] == "Bearer"
    second = client.post("/api/v1/health")
    check_error(second, 405, "http_405")
    assert "GET" in second.headers["allow"]
    assert first.headers[REQUEST_ID_HEADER] != second.headers[REQUEST_ID_HEADER]
    check_error(client.get("/missing"), 404, "http_404")
    assert client.get("/api/v1/health").headers[REQUEST_ID_HEADER]


def test_document_form_and_pagination(client):
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=uuid4())
    url = f"/api/v1/case-files/{uuid4()}/documents"
    response = client.post(
        url,
        data={"title": "   ", "document_type": "syllabus"},
        files={"file": ("test.pdf", b"test", "application/pdf")},
    )
    check_error(response, 422, "invalid_document_title")
    check_error(client.get(url, params={"limit": 101}), 422, "validation_error")


def test_catalog_error(client, monkeypatch):
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=uuid4())

    def missing(*args, **kwargs):
        raise StudyPlanNotFoundError()

    monkeypatch.setattr("src.api.v1.routers.study_plans.get_study_plan", missing)
    response = client.get(f"/api/v1/study-plans/{uuid4()}")
    check_error(response, 404, "study_plan_not_found")


def test_validation_hides_values(client):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "private-value", "password": "xyz"},
    )
    body = check_error(response, 422, "validation_error")
    assert body["errors"]
    assert all(set(e) == {"loc", "type"} for e in body["errors"])
    assert "private-value" not in response.text
    assert "xyz" not in response.text


def test_error_schema(client):
    api = client.get("/openapi.json").json()
    operations = [op for path in api["paths"].values() for op in path.values()]
    assert operations
    for op in operations:
        for key in ("422", "500", "default"):
            content = op["responses"][key]["content"]
            assert content["application/json"]["schema"]["$ref"].endswith(
                "/ErrorResponse"
            )
    errors = api["paths"]["/api/v1/auth/register"]["post"]["responses"]
    for status in ("401", "409", "422", "500"):
        schema = errors[status]["content"]["application/json"]["schema"]
        assert schema["$ref"].endswith("/ErrorResponse")


@pytest.mark.parametrize(
    ("error", "status", "code"),
    [
        (StudyPlanNotFoundError(), 404, "study_plan_not_found"),
        (RoleAssignmentForbiddenError(), 403, "role_assignment_forbidden"),
        (EmailAlreadyRegisteredError("private-value"), 409, "email_already_registered"),
        (DuplicateStudyPlanError(), 409, "duplicate_study_plan"),
        (InvalidCourseCycleError(), 422, "invalid_course_cycle"),
        (StorageUnavailableError("private-value"), 503, "storage_unavailable"),
        (RuntimeError("private-value"), 500, "internal_error"),
    ],
)
def test_safe_errors_and_logs(error, status, code):
    api = FastAPI(debug=True)
    register_error_handlers(api)

    @api.get("/example/{item}")
    def fail(item: str):
        raise error

    stream = StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("src.core.exception_handlers")
    old_level = logger.level
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    try:
        with TestClient(api) as test_client:
            response = test_client.get(
                "/example/private-value?token=private-value",
                headers={"Authorization": "Bearer private-value"},
            )
    finally:
        logger.removeHandler(handler)
        logger.setLevel(old_level)
    body = check_error(response, status, code)
    assert "private-value" not in response.text + stream.getvalue()
    event = json.loads(stream.getvalue())
    assert event["request_id"] == body["request_id"]
    assert event["status_code"] == status
    assert event["error_code"] == code
    assert event["route"] == "/example/{item}"
    assert event["duration_ms"] >= 0
    assert request_id.get() is None


@pytest.mark.parametrize(
    ("data", "status", "code"),
    [(b"bad", 422, "invalid_pdf"), (b"12345", 413, "pdf_too_large")],
)
def test_pdf_errors(data, status, code):
    api = FastAPI()
    register_error_handlers(api)

    @api.get("/pdf")
    def pdf():
        read_and_validate_pdf(BytesIO(data), max_bytes=4, max_pages=1)

    with TestClient(api) as test_client:
        check_error(test_client.get("/pdf"), status, code)
