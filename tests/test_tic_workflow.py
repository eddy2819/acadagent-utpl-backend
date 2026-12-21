from sqlalchemy.exc import IntegrityError

from src.models import (
    CaseFile,
    CaseFileStatusHistory,
    SubmissionDocument,
    TicProposalDocument,
)

"""Pruebas HTTP del flujo TIC con PostgreSQL y MinIO temporales."""

import base64
import os
from datetime import UTC, datetime, timedelta
from io import BytesIO
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from sqlalchemy import select, update

from src.main import app
from src.models import (
    AcademicDomain,
    Role,
    StudyPlan,
    Submission,
    SubmissionIssue,
    TicContext,
    TicRestrictedAnswer,
    User,
    UserRoleAssignment,
)
from src.services.auth.security import create_access_token

API = "/api/v1"


@pytest.mark.parametrize(
    "path",
    [
        "tic/profiles",
        "tic/proposals",
        "tic/calls",
        "tic/surveys",
        "academic-periods",
        f"submissions/{uuid4()}/submit",
    ],
)
def test_requires_auth(path):
    with TestClient(app) as http:
        assert http.post(API + "/" + path, json={}).status_code == 401


@pytest.mark.skipif(
    os.getenv("ACADAGENT_TEST_MINIO") != "1", reason="Usa PostgreSQL y MinIO de Docker"
)
def test_tic_lifecycle(pdf_environment, monkeypatch):
    http, conn, case, other, stranger = pdf_environment
    student, admin = uuid4(), uuid4()
    conn.execute(
        Role.__table__.insert(),
        [
            dict(id=student, code="student", name="Estudiante"),
            dict(id=admin, code="system_admin", name="Administrador"),
        ],
    )
    for uid in conn.scalars(select(User.id)).all():
        conn.execute(
            UserRoleAssignment.__table__.insert().values(user_id=uid, role_id=student)
        )
    aid = uuid4()
    conn.execute(
        User.__table__.insert().values(
            id=aid, email="admin@example.org", password_hash="test-only"
        )
    )
    conn.execute(
        UserRoleAssignment.__table__.insert().values(user_id=aid, role_id=admin)
    )
    manager = {"Authorization": "Bearer " + create_access_token(aid)}
    plan = str(conn.scalar(select(StudyPlan.id)))
    domain = str(uuid4())
    conn.execute(
        AcademicDomain.__table__.insert().values(
            id=UUID(domain), code="DATA", name="Datos"
        )
    )

    def req(method, path, status=200, body=None, headers=None):
        if method == "POST" and path.startswith("/submissions/") and path.endswith("/submit"):
            body = {"academic_confirmed": True, **(body or {})}
        result = http.request(method, API + path, json=body, headers=headers)
        assert result.status_code == status, (path, result.text)
        if status != 204:
            return result.json()

    now = datetime.now(UTC)
    period = dict(
        code="AA",
        name="Periodo",
        start_date=str((now - timedelta(days=5)).date()),
        end_date=str((now + timedelta(days=5)).date()),
    )
    req("POST", "/academic-periods", 403, period)
    period_id = req("POST", "/academic-periods", 201, period, manager)["id"]
    questions = [
        dict(
            code="has_project_experience",
            label="Experiencia",
            order=1,
            type="boolean",
            required=True,
        ),
        dict(code="residence", label="Ciudad", order=2, type="text", restricted=True),
        dict(
            code="proposal_domains",
            label="Intereses",
            order=3,
            type="multi_select",
            catalog="academic_domains",
        ),
    ]
    survey = dict(
        code="TI",
        title="Perfil",
        version=1,
        question_definition={
            "sections": [dict(code="sec", title="Perfil", order=1, questions=questions)]
        },
    )
    survey_id = req("POST", "/tic/surveys", 201, survey, manager)["id"]
    req("POST", f"/tic/surveys/{survey_id}/publish", 200, None, manager)
    call = dict(
        academic_period_id=period_id,
        survey_version_id=survey_id,
        code="AA",
        name="Convocatoria",
        opens_at=(now - timedelta(days=1)).isoformat(),
        closes_at=(now + timedelta(days=1)).isoformat(),
    )
    cid = req("POST", "/tic/calls", 201, call, manager)["id"]
    req("POST", f"/tic/calls/{cid}/study-plans", 201, {"study_plan_id": plan}, manager)
    profile = dict(tic_call_id=cid, study_plan_id=plan)
    req("POST", "/tic/profiles", 409, profile)
    req("POST", f"/tic/calls/{cid}/open", 200, None, manager)
    assert req("GET", f"/tic/calls/{cid}/survey")["id"] == survey_id
    pid = req("POST", "/tic/profiles", 201, profile)["id"]
    path = f"/tic/profiles/{pid}"
    req("GET", path, 404, headers=stranger)
    req("POST", path + "/submit", 422)
    patch = dict(
        academic_answers={"has_project_experience": False},
        restricted_answers={"residence": "CiudadPrivada"},
        domains=[dict(domain_id=domain, usage_type="proposal_interest")],
    )
    monkeypatch.delenv("TIC_PROFILE_KEY", raising=False)
    req("PATCH", path, 503, patch)
    assert not req("GET", path)["domains"]
    monkeypatch.setenv("TIC_PROFILE_KEY", base64.b64encode(os.urandom(32)).decode())
    result = req("PATCH", path, 200, patch)
    assert result["has_restricted_answers"] and "CiudadPrivada" not in str(result)
    assert b"CiudadPrivada" not in conn.scalar(
        select(TicRestrictedAnswer.protected_answers)
    )
    assert req("POST", path + "/submit")["status"] == "submitted"
    req("PATCH", path, 409, patch)
    new = req("POST", path + "/versions", 201)
    assert new["version_number"] == 2 and new["has_restricted_answers"]
    current = new["id"]
    req("POST", f"/tic/profiles/{current}/submit")
    assert req("GET", path + "/history")[1]["status"] == "superseded"
    drafts = f"/case-files/{case}/submissions"
    sid = req("POST", drafts, 201)["id"]
    base = f"/submissions/{sid}"
    submit = base + "/submit"
    req("POST", submit, 422)
    req("POST", submit, 404, headers=stranger)
    args = dict(case_file_id=str(case), tic_call_id=cid)
    versions = []
    for _ in range(2):
        root = req("POST", "/tic/proposals", 201, args)["id"]
        versions.append(f"/tic/proposals/{root}/versions")
    draft = dict(submission_id=sid, stage="summary")
    vid = req("POST", versions[0], 201, draft)["id"]
    req("GET", versions[0] + "/" + vid, 404, headers=stranger)
    req("POST", submit, 422)
    data = dict(
        **draft,
        title="Datos",
        problem_statement="Problema",
        application_context="TI",
        province="Loja",
        canton="Loja",
        parish="Valle",
        domain_id=domain,
        general_objective="Analizar",
        specific_objectives=[
            dict(description=x) for x in ["Medir", "Probar", "Validar"]
        ],
        components=[dict(objective_position=1, description="Diseñar")],
        references=[dict(citation="Referencia")],
        expected_results=[dict(objective_position=2, description="Resultado")],
    )
    temp = req("POST", versions[1], 201, data)
    req("DELETE", versions[1] + "/" + temp["id"], 204)
    req("POST", versions[1], 201, data)
    req("POST", submit, 422)
    url = versions[0] + "/" + vid
    req("PUT", url, 200, data)
    req("POST", submit, 422)
    data["title"] = "Gestión"
    saved = req("PUT", url, 200, data)
    assert (
        saved["components"][0]["objective_id"] == saved["specific_objectives"][0]["id"]
    )
    req("POST", submit, 422, {"profile_id": pid})
    assert req("GET", url)["submitted_at"] is None
    pdf = PdfWriter()
    pdf.add_blank_page(width=300, height=300)
    buffer = BytesIO()
    pdf.write(buffer)

    def upload():
        return http.post(
            API + base + "/pdfs",
            data=dict(title="Resumen", document_type="tic_proposal"),
            files={"file": ("tic.pdf", buffer.getvalue(), "application/pdf")},
        )

    conn.execute(
        SubmissionIssue.__table__.insert().values(
            submission_id=UUID(sid),
            code="REVIEW",
            detail="Revisar adjunto",
            is_blocking=True,
        )
    )
    req("POST", submit, 409)
    conn.execute(
        update(SubmissionIssue)
        .where(SubmissionIssue.submission_id == UUID(sid))
        .values(resolved_at=datetime.now(UTC), resolution_reason="Revisado")
    )
    assert upload().status_code == 201
    attachments = req("GET", base + "/documents")
    assert attachments
    assert (
        conn.scalar(select(CaseFile.current_status).where(CaseFile.id == case))
        == "draft"
    )
    attachment_id = UUID(attachments[0]["version"]["id"])
    conn.execute(
        TicProposalDocument.__table__.insert().values(
            proposal_version_id=UUID(vid),
            submission_id=UUID(sid),
            document_version_id=attachment_id,
            document_role="main",
        )
    )
    result = req("POST", submit, 200, {"profile_id": current})
    assert result["review_status"] == "submitted"
    assert (
        conn.scalar(select(CaseFile.current_status).where(CaseFile.id == case))
        == "received"
    )
    assert (
        conn.scalar(
            select(CaseFileStatusHistory.previous_status).where(
                CaseFileStatusHistory.case_file_id == case,
                CaseFileStatusHistory.new_status == "received",
            )
        )
        == "draft"
    )
    assert conn.scalar(select(TicContext.profile_id)) == UUID(current)
    assert req("GET", url)["submitted_at"] == result["submitted_at"]
    assert req("GET", base + "/documents") == attachments
    assert upload().status_code == 409
    req("PUT", url, 409, data)
    req("DELETE", url, 409)
    req("POST", submit, 409)
    sid2 = req("POST", drafts, 201)["id"]
    for i, path_v in enumerate(versions):
        rev = req(
            "POST",
            path_v,
            201,
            {**data, "title": f"Revisión {i}", "submission_id": sid2},
        )
        assert rev["version_number"] == 2
    with pytest.raises(IntegrityError), conn.begin_nested():
        conn.execute(
            TicProposalDocument.__table__.insert().values(
                proposal_version_id=UUID(rev["id"]),
                submission_id=UUID(sid2),
                document_version_id=attachment_id,
                document_role="annex",
            )
        )
    conn.execute(
        SubmissionDocument.__table__.insert().values(
            submission_id=UUID(sid2), document_version_id=attachment_id
        )
    )
    with pytest.raises(IntegrityError), conn.begin_nested():
        conn.execute(
            TicProposalDocument.__table__.insert().values(
                proposal_version_id=UUID(rev["id"]),
                submission_id=UUID(sid),
                document_version_id=attachment_id,
                document_role="annex",
            )
        )
    retry = f"/submissions/{sid2}/submit"
    req("POST", retry, 409)
    conn.execute(
        update(Submission)
        .where(Submission.id == UUID(sid))
        .values(review_status="requires_correction")
    )
    req("POST", retry)
    assert conn.scalar(
        select(TicContext.profile_missing).where(TicContext.submission_id == UUID(sid2))
    )
    sid3 = req("POST", drafts, 201)["id"]
    expanded = {**data, "stage": "extended", "submission_id": sid3}
    req("POST", versions[0], 201, expanded)
    final = f"/submissions/{sid3}/submit"
    req("POST", final, 409)
    conn.execute(
        update(Submission)
        .where(Submission.id == UUID(sid2))
        .values(review_status="accepted")
    )
    req("POST", final)
    receipt = req("GET", f"/submissions/{sid}/tic")
    assert receipt["profile_id"] == current and len(receipt["versions"]) == 2
    req("GET", f"/submissions/{sid}/tic", 404, headers=stranger)
    req("POST", f"/tic/calls/{cid}/close", 200, None, manager)
    req("POST", f"/tic/profiles/{current}/versions", 409)
