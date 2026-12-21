"""PostgreSQL aislado por esquema y rollback; nunca usa las tablas de aplicación."""

import importlib
import os
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.db.base import Base
from src.db.session import get_engine, get_session
from src.main import app
from src.models import (
    AcademicDomain,
    AcademicPeriod,
    AcademicProgram,
    DeliveryMode,
    Role,
    StudyPlan,
    StudyPlanCourse,
    Submission,
    TicAcademicProfile,
    TicCall,
    TicCallStudyPlan,
    TicContext,
    TicSurveyVersion,
    User,
    UserRoleAssignment,
)
from src.schemas.academic_requirements import AcademicRequirements
from src.schemas.intake import Start
from src.schemas.tic_academic_profile import TicAcademicProfileCreate
from src.schemas.tic_call_study_plan import PlanConfiguration
from src.schemas.tic_proposal import TicProposalCreate
from src.schemas.tic_proposal_version import TicProposalVersionCreate
from src.schemas.tic_workflow import ProfilePatch
from src.services.academic_catalog.prerequisites import (
    add_prerequisite,
    initialize_requirements,
)
from src.services.auth.security import create_access_token
from src.services.proposal_validation import intake, profiles, proposals
from src.services.proposal_validation.academic_context import (
    AcademicContextService,
    choose,
)
from src.services.proposal_validation.common import TicError
from src.services.proposal_validation.configuration import configure


def test_empty_selection():
    invalid = []
    result = choose([], uuid4(), "study_plan_id", invalid)
    assert result.selected_id is None and invalid == ["study_plan_id"]


def test_endpoint_requires_authentication():
    with TestClient(app) as client:
        assert client.get("/api/v1/tic/academic-context").status_code == 401


@pytest.fixture(scope="module")
def isolated_connection():
    if os.getenv("ACADAGENT_TEST_POSTGRES") != "1":
        pytest.skip("Define ACADAGENT_TEST_POSTGRES=1 para PostgreSQL aislado")
    with get_engine().connect() as conn:
        tx = conn.begin()
        name = "test_context_" + uuid4().hex
        conn.exec_driver_sql(f'CREATE SCHEMA "{name}"')
        conn.exec_driver_sql(f'SET LOCAL search_path TO "{name}", pg_catalog')
        assert conn.scalar(text("select current_schema()")) == name
        Base.metadata.create_all(conn)
        migration = importlib.import_module(
            "migrations.versions.d92a4e6b810f_tic_academic_context"
        )
        with Operations.context(MigrationContext.configure(conn)):
            migration.install_guards()
        try:
            yield conn
        finally:
            tx.rollback()  # También revierte CREATE SCHEMA; no DROP ni TRUNCATE.


@pytest.fixture
def db(isolated_connection):
    with Session(
        isolated_connection, join_transaction_mode="create_savepoint"
    ) as session:
        yield session
        session.rollback()


@pytest.fixture
def catalog(db):
    now = datetime.now(UTC)
    student = User(email=f"{uuid4()}@example.test", password_hash="test-only")
    program = AcademicProgram(code="DEMO", name="Carrera demo")
    mode = DeliveryMode(code="ONLINE", name="En línea demo")
    period = AcademicPeriod(
        code="DEMO",
        name="Periodo demo",
        start_date=date(2020, 1, 1),
        end_date=date(2030, 1, 1),
    )
    survey = TicSurveyVersion(
        code="DEMO",
        title="Perfil demo",
        version=1,
        published_at=now,
        question_definition={
            "sections": [
                {
                    "code": "profile",
                    "title": "Perfil",
                    "order": 1,
                    "questions": [
                        {
                            "code": "has_project_experience",
                            "label": "Experiencia",
                            "order": 1,
                            "type": "boolean",
                            "required": True,
                        }
                    ],
                }
            ]
        },
    )
    domain = AcademicDomain(code="DEMO", name="Dominio demo")
    db.add_all([student, program, mode, period, survey, domain])
    db.flush()
    plan = StudyPlan(
        program_id=program.id,
        delivery_mode_id=mode.id,
        version="demo-1",
        valid_from=date(2020, 1, 1),
        cycle_count=9,
    )
    call = TicCall(
        academic_period_id=period.id,
        survey_version_id=survey.id,
        code="DEMO",
        name="Convocatoria demo",
        status="open",
        opens_at=now - timedelta(days=1),
        closes_at=now + timedelta(days=1),
    )
    db.add_all([plan, call])
    db.flush()
    db.add(TicCallStudyPlan(tic_call_id=call.id, study_plan_id=plan.id))
    db.add(
        StudyPlanCourse(
            study_plan_id=plan.id,
            code="DEMO",
            name="Titulación demo",
            cycle=9,
            credits=3,
            hours=144,
        )
    )
    db.flush()
    return dict(
        student=student,
        program=program,
        mode=mode,
        plan=plan,
        call=call,
        survey=survey,
        domain=domain,
    )


def resolve(db, c, **filters):
    return AcademicContextService(db).resolve(c["student"].id, **filters)


def new_plan(db, c, **overrides):
    plan = StudyPlan(
        program_id=c["program"].id,
        delivery_mode_id=c["mode"].id,
        version=uuid4().hex,
        valid_from=date(2020, 1, 1),
    )
    for k, v in overrides.items():
        setattr(plan, k, v)
    db.add(plan)
    db.flush()
    return plan


def draft(db, c, **kw):
    return intake.start(
        db,
        c["student"].id,
        Start(study_plan_id=c["plan"].id, tic_call_id=c["call"].id, **kw),
    )


def prepared(db, c):
    d = draft(db, c, academic_confirmed=True)
    for n in range(2):
        p = proposals.create(
            db,
            c["student"].id,
            TicProposalCreate(case_file_id=d.case_file_id, tic_call_id=c["call"].id),
        )
        proposals.save(
            db,
            c["student"].id,
            p.id,
            TicProposalVersionCreate(
                submission_id=d.submission_id,
                stage="summary",
                title=f"Propuesta demo {n}",
                problem_statement="Problema demo",
                general_objective="Objetivo demo",
                domain_id=c["domain"].id,
                application_context="Aplicación demo",
                province="Provincia demo",
                canton="Cantón demo",
                parish="Parroquia demo",
                specific_objectives=[
                    {"description": f"Objetivo específico demo {i}"} for i in range(3)
                ],
            ),
        )
    return d


def test_single_new_student_and_no_duplicate(db, catalog):
    c = catalog
    before = db.scalar(select(func.count()).select_from(StudyPlanCourse))
    response = resolve(db, c)
    assert all(
        getattr(response, f).auto_selected
        for f in ("program", "modality", "study_plan", "call")
    )
    assert (
        response.verification_status == "unverified" and response.requires_confirmation
    )
    assert not response.survey["completed"] and not response.survey["required"]
    first = draft(db, c)
    assert draft(db, c) == first
    assert db.scalar(select(func.count()).select_from(TicAcademicProfile)) == 0
    assert db.scalar(select(func.count()).select_from(StudyPlanCourse)) == before
    if output_dir := os.getenv("ACADAGENT_TEST_ARTIFACT_DIR"):
        output = Path(output_dir)
        output.mkdir(parents=True, exist_ok=True)
        (output / "academic-context-test-response.json").write_text(
            response.model_dump_json(indent=2), encoding="utf-8"
        )


def test_multiple_programs_and_change(db, catalog):
    c = catalog
    program = AcademicProgram(code="SECOND", name="Otra carrera demo")
    db.add(program)
    db.flush()
    other = new_plan(db, c, program_id=program.id)
    assert resolve(db, c).requires_selection == ["program"]
    response = resolve(
        db, c, program_id=program.id, study_plan_id=c["plan"].id, call_id=c["call"].id
    )
    assert response.study_plan.selected_id == other.id
    assert set(response.invalidated_fields) == {"study_plan_id", "call_id"}
    assert response.call.selected_id is None


def test_multiple_modes(db, catalog):
    mode = DeliveryMode(code="CAMPUS", name="Presencial demo")
    db.add(mode)
    db.flush()
    new_plan(db, catalog, delivery_mode_id=mode.id)
    assert resolve(db, catalog).requires_selection == ["modality"]


def test_single_call_does_not_infer_plan(db, catalog):
    new_plan(db, catalog)
    response = resolve(db, catalog, call_id=catalog["call"].id)
    assert response.requires_selection == ["study_plan"]
    assert response.study_plan.selected_id is None and response.call.selected_id is None


def test_multiple_calls(db, catalog):
    c = catalog
    call = TicCall(
        academic_period_id=c["call"].academic_period_id,
        survey_version_id=c["survey"].id,
        code="SECOND",
        name="Segunda demo",
        status="open",
        opens_at=c["call"].opens_at,
        closes_at=c["call"].closes_at,
    )
    db.add(call)
    db.flush()
    db.add(TicCallStudyPlan(tic_call_id=call.id, study_plan_id=c["plan"].id))
    db.flush()
    assert resolve(db, c).requires_selection == ["call"]


@pytest.mark.parametrize(
    "status", ["closed", "cancelled", "draft", "expired", "future"]
)
def test_unavailable_call_and_independent_draft(db, catalog, status):
    c = catalog
    if status == "expired":
        c["call"].closes_at = datetime.now(UTC) - timedelta(seconds=1)
    elif status == "future":
        c["call"].opens_at = datetime.now(UTC) + timedelta(hours=1)
    else:
        c["call"].status = status
    db.flush()
    response = resolve(db, c)
    assert "no_call_available" in response.blocking_reasons
    assert response.can_save_draft and response.can_upload and not response.can_submit
    d = intake.start(db, c["student"].id, Start(study_plan_id=c["plan"].id))
    assert db.get(Submission, d.submission_id).review_status.value == "draft"
    assert db.get(TicContext, d.submission_id) is None
    with pytest.raises(TicError):
        draft(db, c)


def test_attach_draft_and_incompatible_ids(db, catalog):
    c = catalog
    other = new_plan(db, c)
    with pytest.raises(TicError):
        intake.start(
            db, c["student"].id, Start(study_plan_id=other.id, tic_call_id=c["call"].id)
        )
    d = intake.start(db, c["student"].id, Start(study_plan_id=c["plan"].id))
    result = draft(db, c, submission_id=d.submission_id)
    assert result == d and db.get(TicContext, d.submission_id)


def test_optional_profile_omitted_and_deadline_revalidated(db, catalog):
    c = catalog
    d = prepared(db, c)
    old = c["call"].closes_at
    c["call"].closes_at = datetime.now(UTC) - timedelta(seconds=1)
    db.flush()
    with pytest.raises(TicError, match="no admite"):
        proposals.submit(db, c["student"].id, d.submission_id, None)
    c["call"].closes_at = old
    db.flush()
    s = proposals.submit(db, c["student"].id, d.submission_id, None)
    assert s.submitted_at and db.get(TicContext, s.id).profile_missing
    with pytest.raises(IntegrityError), db.begin_nested():
        db.get(TicContext, s.id).academic_snapshot = {"tampered": True}
        db.flush()
    with pytest.raises(IntegrityError), db.begin_nested():
        c["plan"].version = "tampered"
        db.flush()


def test_required_profile_completed_and_history(db, catalog):
    c = catalog
    configure(
        db,
        c["student"].id,
        c["call"].id,
        c["plan"].id,
        PlanConfiguration(profile_required=True),
    )
    d = prepared(db, c)
    with pytest.raises(TicError, match="requiere un perfil"):
        proposals.submit(db, c["student"].id, d.submission_id, None)
    p = profiles.create(
        db,
        c["student"].id,
        TicAcademicProfileCreate(study_plan_id=c["plan"].id, tic_call_id=c["call"].id),
    )
    profiles.update(
        db,
        c["student"].id,
        p.id,
        ProfilePatch(academic_answers={"has_project_experience": False}),
    )
    profiles.update(db, c["student"].id, p.id)
    assert resolve(db, c).survey["completed"]
    proposals.submit(db, c["student"].id, d.submission_id, p.id)
    assert db.get(TicContext, d.submission_id).profile_id == p.id
    corrected = profiles.create(db, c["student"].id, source_id=p.id)
    profiles.update(db, c["student"].id, corrected.id)
    assert db.get(TicAcademicProfile, p.id).academic_answers == {
        "has_project_experience": False
    }
    assert db.get(TicContext, d.submission_id).profile_id == p.id


def test_survey_version_override_and_configuration_locked(db, catalog):
    c = catalog
    v = TicSurveyVersion(
        code="DEMO",
        version=2,
        title="Nuevo perfil demo",
        question_definition=c["survey"].question_definition,
        published_at=datetime.now(UTC),
    )
    db.add(v)
    db.flush()
    configure(
        db,
        c["student"].id,
        c["call"].id,
        c["plan"].id,
        PlanConfiguration(survey_version_id=v.id),
    )
    p = profiles.create(
        db,
        c["student"].id,
        TicAcademicProfileCreate(study_plan_id=c["plan"].id, tic_call_id=c["call"].id),
    )
    assert p.survey_version_id == v.id
    with pytest.raises(TicError, match="configuración ya"):
        configure(db, c["student"].id, c["call"].id, c["plan"].id, PlanConfiguration())
    with pytest.raises(IntegrityError), db.begin_nested():
        v.title = "Alterado"
        db.flush()


def test_idempotent_prerequisites(db, catalog):
    c = catalog
    course = db.scalar(
        select(StudyPlanCourse).where(StudyPlanCourse.study_plan_id == c["plan"].id)
    )
    req = StudyPlanCourse(study_plan_id=c["plan"].id, code="REQ", name="Requisito demo")
    db.add(req)
    db.flush()
    for _ in range(2):
        add_prerequisite(db, c["plan"].id, course.id, req.id)
    assert db.scalar(text("select count(*) from course_prerequisites")) == 1
    assert db.scalar(select(func.count()).select_from(StudyPlanCourse)) == 2
    with pytest.raises(TicError):
        add_prerequisite(db, c["plan"].id, req.id, course.id)
    data = AcademicRequirements(
        graduation_language_requirement="B1",
        prerequisites=[{"course_id": course.id, "prerequisite_id": req.id}],
    )
    for _ in range(2):
        initialize_requirements(db, None, c["plan"].id, data)
    assert db.scalar(text("select count(*) from course_prerequisites")) == 1
    assert c["plan"].graduation_language_requirement == "B1"


def test_http_context_and_authorization(db, catalog):
    c = catalog
    role = Role(code="student", name="Estudiante demo")
    db.add(role)
    db.flush()
    db.add(UserRoleAssignment(user_id=c["student"].id, role_id=role.id))
    db.flush()
    app.dependency_overrides[get_session] = lambda: db
    try:
        with TestClient(
            app,
            headers={"Authorization": "Bearer " + create_access_token(c["student"].id)},
        ) as client:
            response = client.get("/api/v1/tic/academic-context")
            assert response.status_code == 200, response.text
            assert response.json()["study_plan"]["selected_id"] == str(c["plan"].id)
            assert (
                client.put(
                    f"/api/v1/tic/calls/{c['call'].id}/study-plans/{c['plan'].id}/configuration",
                    json={},
                ).status_code
                == 403
            )
    finally:
        app.dependency_overrides.pop(get_session, None)


def test_confirmation_is_required_for_new_intake(db, catalog):
    c = catalog
    d = draft(db, c)
    with pytest.raises(TicError, match="Confirma"):
        proposals.submit(db, c["student"].id, d.submission_id, None)
    assert db.get(TicContext, d.submission_id).academic_confirmed_at is None
    draft(db, c, academic_confirmed=True)
    assert db.get(TicContext, d.submission_id).academic_confirmed_at is not None


def test_profiles_are_independent_per_plan(db, catalog):
    c = catalog
    other = new_plan(db, c)
    db.add(TicCallStudyPlan(tic_call_id=c["call"].id, study_plan_id=other.id))
    db.flush()
    for pid in (c["plan"].id, other.id):
        p = profiles.create(
            db,
            c["student"].id,
            TicAcademicProfileCreate(study_plan_id=pid, tic_call_id=c["call"].id),
        )
        assert p.version_number == 1 and p.study_plan_id == pid


def test_plan_filter_resolves_parents_without_inventing_verification(db, catalog):
    c = catalog
    response = resolve(db, c, study_plan_id=c["plan"].id)
    assert response.program.selected_id == c["program"].id
    assert response.verification_status == "unverified"


def test_one_proposal_configuration_is_enforced(db, catalog):
    c = catalog
    configure(
        db,
        c["student"].id,
        c["call"].id,
        c["plan"].id,
        PlanConfiguration(required_proposals=1),
    )
    assert resolve(db, c).required_proposals == 1
    # La segunda versión excede el límite en la configuración, no una constante.
    with pytest.raises(TicError, match="máximo"):
        prepared(db, c)


def test_incompatible_survey_is_rejected_by_database(db, catalog):
    c = catalog
    survey = TicSurveyVersion(
        code="OTHER",
        version=1,
        title="Otro perfil demo",
        question_definition=c["survey"].question_definition,
        published_at=datetime.now(UTC),
    )
    db.add(survey)
    db.flush()
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(
            TicAcademicProfile(
                student_id=c["student"].id,
                study_plan_id=c["plan"].id,
                tic_call_id=c["call"].id,
                survey_version_id=survey.id,
                version_number=1,
            )
        )
        db.flush()
