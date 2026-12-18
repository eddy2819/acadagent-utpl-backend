"""Contratos de escritura y restricciones de integridad del núcleo académico."""

import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.models import (
    CaseFile,
    Document,
    DocumentImport,
    DocumentImportItem,
    DocumentVersion,
    StudentAcademicRecord,
    StudyPlan,
    Submission,
    User,
)
from src.schemas.academic_program import AcademicProgramCreate, AcademicProgramUpdate
from src.schemas.delivery_mode import DeliveryModeUpdate
from src.schemas.document_import import DocumentImportCreate
from src.schemas.document_import_item import DocumentImportItemCreate
from src.schemas.student_academic_record import (
    StudentAcademicRecordCreate,
    StudentAcademicRecordUpdate,
)
from src.schemas.study_plan import StudyPlanByIdCreate, StudyPlanCreate, StudyPlanRead
from src.schemas.tic_call_study_plan import TicCallStudyPlanUpdate
from src.schemas.tic_proposal_document import TicProposalDocumentCreate
from src.services.academic_catalog.service import create_study_plan, list_study_plans


def test_catalog_and_plan_contracts():
    assert AcademicProgramCreate(code=" ti ", name=" TI ").code == "TI"
    assert AcademicProgramUpdate(description=None).model_fields_set == {"description"}
    data = dict(
        program_id=uuid4(),
        delivery_mode_id=uuid4(),
        version="2026",
        valid_from="2026-01-01",
    )
    assert StudyPlanByIdCreate(**data).program_id == data["program_id"]
    with pytest.raises(ValidationError):
        StudyPlanByIdCreate(
            **data, admission_from="2026-02-01", admission_until="2026-01-01"
        )


@pytest.mark.parametrize(
    "contract,data",
    [
        (
            StudentAcademicRecordCreate,
            dict(study_plan_id=uuid4(), verification_status="verified"),
        ),
        (StudentAcademicRecordCreate, dict(study_plan_id=uuid4(), student_id=uuid4())),
        (StudentAcademicRecordUpdate, dict(current_cycle=True)),
        (StudentAcademicRecordUpdate, {}),
        (
            DocumentImportCreate,
            dict(process_type="proposal_validation", user_id=uuid4()),
        ),
        (
            DocumentImportCreate,
            dict(process_type="proposal_validation", status="confirmed"),
        ),
        (
            DocumentImportItemCreate,
            dict(document_version_id=uuid4(), document_role="proposal", position=1),
        ),
        (
            TicProposalDocumentCreate,
            dict(document_version_id=uuid4(), document_role="invalid"),
        ),
        (TicCallStudyPlanUpdate, dict(is_active="false")),
        (DeliveryModeUpdate, dict(name=None)),
    ],
)
def test_reject_invalid_input(contract, data):
    with pytest.raises(ValidationError):
        contract.model_validate(data)


docker = pytest.mark.skipif(
    os.getenv("ACADAGENT_TEST_MINIO") != "1", reason="Usa el entorno temporal de Docker"
)


@docker
def test_catalog_compatibility(pdf_environment):
    _, conn, *_ = pdf_environment
    with Session(conn, join_transaction_mode="create_savepoint") as db:
        first = create_study_plan(
            db,
            StudyPlanCreate(
                program_code="ti",
                program_name="TI",
                version="2023",
                delivery_mode="Presencial",
                valid_from="2023-01-01",
            ),
        )
        second = create_study_plan(
            db,
            StudyPlanByIdCreate(
                program_id=first.program_id,
                delivery_mode_id=first.delivery_mode_id,
                version="2024",
                valid_from="2024-01-01",
            ),
        )
        response = StudyPlanRead.model_validate(second)
        assert response.program_code == "TI" and response.delivery_mode == "Presencial"
        assert len(list_study_plans(db, 0, 10, "TI")) == 3


@docker
def test_import_and_records_integrity(pdf_environment):
    _, conn, case, other, _ = pdf_environment
    user = conn.scalar(select(CaseFile.applicant_id).where(CaseFile.id == case))
    stranger = conn.scalar(select(User.id).where(User.id != user))
    plan = conn.scalar(select(StudyPlan.id))

    def insert(model, **fields):
        conn.execute(model.__table__.insert().values(**fields))

    def reject(model, **fields):
        with pytest.raises(IntegrityError), conn.begin_nested():
            insert(model, **fields)

    now = datetime.now(UTC)
    fields = dict(student_id=user, study_plan_id=plan)
    reject(
        StudentAcademicRecord,
        **fields,
        verification_status="verified",
        verified_by=user,
        verified_at=now,
    )
    insert(StudentAcademicRecord, **fields, is_primary=True)
    reject(StudentAcademicRecord, **fields)
    imp = uuid4()
    base = dict(
        user_id=user,
        process_type="proposal_validation",
        expires_at=now + timedelta(hours=1),
    )
    reject(DocumentImport, **base, status="confirmed")
    insert(DocumentImport, **base, id=imp)
    doc = uuid4()
    insert(Document, id=doc, title="Prueba", document_type="tic_proposal")
    for i, author in enumerate((user, stranger), 1):
        vid = uuid4()
        insert(
            DocumentVersion,
            id=vid,
            document_id=doc,
            uploaded_by=author,
            version_number=i,
            bucket="test",
            object_key=str(vid),
            sha256="a" * 64,
            mime_type="application/pdf",
            size_bytes=12,
        )
        item = dict(
            import_id=imp,
            user_id=user,
            document_version_id=vid,
            document_role="proposal",
            position=i,
        )
        if author == user:
            insert(DocumentImportItem, **item)
            reject(DocumentImportItem, **{**item, "position": 3})
        else:
            reject(DocumentImportItem, **item)
            reject(DocumentImportItem, **{**item, "user_id": stranger})
    sid = uuid4()
    insert(Submission, id=sid, case_file_id=other, submission_number=1)
    reject(
        DocumentImport,
        **base,
        status="confirmed",
        submission_id=sid,
        case_file_id=case,
        confirmed_at=now,
    )
