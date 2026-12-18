"""Transacciones compartidas por inicio manual y confirmación de importaciones."""

from sqlalchemy import select

from src.enums import AcademicRecordStatus, CaseFileStatus, SubmissionStatus
from src.models import (
    ApplicantProfile,
    CaseFile,
    Document,
    DocumentVersion,
    Submission,
    TicContext,
    TicProposalDocument,
)
from src.models import StudentAcademicRecord as Record
from src.schemas.intake import Draft
from src.schemas.student_academic_record import StudentAcademicRecordCreate
from src.schemas.tic_academic_profile import TicAcademicProfileCreate
from src.schemas.tic_call import TicCallRead
from src.schemas.tic_proposal import TicProposalCreate
from src.services.academic_catalog.registry import records, save_record
from src.services.submissions.service import link_version

from . import profiles, proposals
from .common import TicError, audit, invalid
from .eligibility import available, require_eligible


def context(db, actor, pid):
    rows = db.scalars(
        records(db, actor).where(Record.status == AcademicRecordStatus.ACTIVE)
    ).all()
    if not pid and rows and (len(rows) == 1 or rows[0].is_primary):
        pid = rows[0].study_plan_id
    calls = db.scalars(available(pid)).all() if pid else []
    cid = calls[0].id if len(calls) == 1 else None
    drafts = db.execute(
        select(Submission.id, TicContext.tic_call_id)
        .join(TicContext, TicContext.submission_id == Submission.id)
        .where(
            TicContext.student_id == actor,
            TicContext.study_plan_id == pid,
            Submission.review_status == SubmissionStatus.DRAFT,
        )
    ).all()
    return {
        "study_plan_id": pid,
        "suggested_call_id": cid,
        "calls": [TicCallRead.model_validate(c) for c in calls],
        "drafts": [{"submission_id": sid, "tic_call_id": call} for sid, call in drafts],
        "next_action": "select_plan"
        if not pid
        else "continue_draft"
        if drafts
        else "no_call"
        if not calls
        else "select_call"
        if not cid
        else "review_context",
    }


def start(db, actor, data):
    """Primera entrega resumen. Las correcciones conservan su expediente original."""
    profiles.lock_student(db, actor)
    pid, cid = data.study_plan_id, data.tic_call_id
    require_eligible(db, cid, pid)
    previous = db.scalar(
        select(Submission)
        .join(TicContext, TicContext.submission_id == Submission.id)
        .where(
            TicContext.student_id == actor,
            TicContext.study_plan_id == pid,
            TicContext.tic_call_id == cid,
        )
        .order_by(
            Submission.submission_number.desc(),
            Submission.created_at.desc(),
            Submission.id,
        )
        .limit(1)
        .with_for_update(of=Submission)
    )
    if previous:
        ctx = db.get(TicContext, previous.id)
        if previous.review_status != SubmissionStatus.DRAFT or ctx.stage != "summary":
            raise TicError(
                "existing_case", "Ya existe una entrega. Continúa en tu expediente."
            )
        proposals.case_for_edit(db, actor, previous.case_file_id)
        return Draft(case_file_id=previous.case_file_id, submission_id=previous.id)
    case = CaseFile(
        applicant_id=actor,
        target_study_plan_id=pid,
        process_type="proposal_validation",
        current_status=CaseFileStatus.DRAFT,
    )
    db.add(case)
    db.flush()
    s = Submission(
        case_file_id=case.id, submission_number=1, review_status=SubmissionStatus.DRAFT
    )
    db.add(s)
    db.flush()
    db.add(
        TicContext(
            submission_id=s.id,
            case_file_id=case.id,
            tic_call_id=cid,
            student_id=actor,
            study_plan_id=pid,
            stage="summary",
            profile_missing=True,
        )
    )
    audit(db, actor, case, "tic.case.started")
    db.flush()
    return Draft(case_file_id=case.id, submission_id=s.id)


def apply_profile(db, actor, data):
    if data.full_name:
        profile = db.get(ApplicantProfile, actor)
        if not profile:
            db.add(ApplicantProfile(user_id=actor, full_name=data.full_name))
        elif not profile.full_name:
            profile.full_name = data.full_name
        elif profile.full_name != data.full_name:
            raise invalid("Nombre distinto del registrado. Revisa la cuenta.")
    existing = db.scalar(
        records(db, actor).where(
            Record.study_plan_id == data.study_plan_id,
            Record.status == AcademicRecordStatus.ACTIVE,
        )
    )
    if not existing:
        save_record(
            db,
            actor,
            StudentAcademicRecordCreate(
                study_plan_id=data.study_plan_id,
                current_cycle=data.current_cycle,
                admission_period_id=data.admission_period_id,
            ),
        )
    elif any(
        value is not None and getattr(existing, key) != value
        for key, value in [
            ("current_cycle", data.current_cycle),
            ("admission_period_id", data.admission_period_id),
        ]
    ):
        raise invalid(
            "Actualiza primero tu trayectoria. No se sobrescribe con datos del PDF."
        )
    if data.profile_patch:
        p = db.scalar(profiles.history(actor, data.tic_call_id).limit(1))
        if not p:
            p = profiles.create(
                db,
                actor,
                TicAcademicProfileCreate(
                    study_plan_id=data.study_plan_id, tic_call_id=data.tic_call_id
                ),
            )
        if p.study_plan_id != data.study_plan_id or p.status.value != "draft":
            raise invalid(
                "Usa un borrador de perfil del mismo plan o elimina profile_patch."
            )
        profiles.update(db, actor, p.id, data.profile_patch)
    db.flush()


def register(db, actor, data, items):
    draft = start(db, actor, data)
    apply_profile(db, actor, data)
    pending = {x.document_version_id for x in items}
    if pending != {x.document_version_id for x in data.proposals}:
        raise invalid("Confirma exactamente los PDF importados.")
    for item in data.proposals:
        vid = item.document_version_id
        doc = db.scalar(
            select(Document)
            .join(DocumentVersion, DocumentVersion.document_id == Document.id)
            .where(
                DocumentVersion.id == vid,
                DocumentVersion.uploaded_by == actor,
                Document.case_file_id.is_(None),
            )
            .with_for_update(of=Document)
        )
        if not doc:
            raise invalid("El PDF ya está vinculado o no pertenece al estudiante.")
        doc.case_file_id = draft.case_file_id
        db.flush()
        link_version(db, actor, draft.submission_id, vid)
        db.flush()
        root = proposals.create(
            db,
            actor,
            TicProposalCreate(
                case_file_id=draft.case_file_id, tic_call_id=data.tic_call_id
            ),
        )
        version = proposals.save(
            db, actor, root.id, item.as_version(draft.submission_id)
        )
        db.add(
            TicProposalDocument(
                submission_id=draft.submission_id,
                proposal_version_id=version.id,
                document_version_id=vid,
                document_role="main",
            )
        )
        db.flush()
    return draft
