from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from pydantic import Field, ValidationError
from sqlalchemy import delete, func, select

from src.enums import CaseFileStatus, SubmissionStatus, TicProfileStatus
from src.models import (
    AcademicDomain,
    CaseFile,
    CaseFileStatusHistory,
    StudyPlan,
    Submission,
    SubmissionIssue,
    TicAcademicProfile,
    TicContext,
)
from src.models import TicExpectedResult as Result
from src.models import TicProposal as Proposal
from src.models import TicProposalComponent as Component
from src.models import TicProposalReference as Reference
from src.models import TicProposalVersion as Version
from src.models import TicSpecificObjective as Objective
from src.schemas.tic_proposal_version import (
    TicProposalSummarySubmit,
    TicProposalVersionCreate,
    TicProposalVersionRead,
)
from src.schemas.tic_specific_objective import TicSpecificObjectiveCreate
from src.schemas.tic_workflow import ProposalVersionDetail
from src.services.submissions.service import get_submission

from .academic_context import snapshot
from .common import TicError, active_call, audit, invalid, missing
from .configuration import configuration
from .eligibility import require_eligible
from .profiles import lock_student
from src.services.proposal_validation.curriculum_context import (
    CurriculumContextService,
)


CHILDREN = {
    "specific_objectives": Objective,
    "references": Reference,
    "components": Component,
    "expected_results": Result,
}
SUMMARY_COUNT = 2


class ExtendedSubmit(TicProposalSummarySubmit):
    # pyrefly: ignore[bad-override]
    stage: Literal["extended"]
    specific_objectives: list[TicSpecificObjectiveCreate] = Field(min_length=1)


def case_for_edit(db, actor, cid):
    case = db.scalar(
        select(CaseFile)
        .where(CaseFile.id == cid, CaseFile.applicant_id == actor)
        .with_for_update()
    )
    if not case:
        raise missing()
    if case.process_type != "proposal_validation" or case.current_status not in (
        CaseFileStatus.DRAFT,
        CaseFileStatus.RECEIVED,
        CaseFileStatus.PENDING_INFORMATION,
    ):
        raise TicError(
            "case_unavailable", "Se necesita un expediente TIC que admita entregas."
        )
    return case


def owned(actor):
    return (
        select(Proposal)
        .join(CaseFile, CaseFile.id == Proposal.case_file_id)
        .where(CaseFile.applicant_id == actor)
    )


def get(db, actor, pid):
    proposal = db.scalar(owned(actor).where(Proposal.id == pid))
    if not proposal:
        raise missing()
    return proposal


def create(db, actor, data):
    case = case_for_edit(db, actor, data.case_file_id)
    require_eligible(db, data.tic_call_id, case.target_study_plan_id)
    p = Proposal(**data.model_dump())
    db.add(p)
    db.flush()
    audit(db, actor, p, "tic.proposal.created")
    return p


def versions(pid):
    return (
        select(Version)
        .where(Version.proposal_id == pid)
        .order_by(Version.version_number.desc())
    )


def detail(db, v):
    if v is None:
        raise missing()
    items = {
        name: list(
            db.scalars(
                select(model).where(model.version_id == v.id).order_by(model.position)
            )
        )
        for name, model in CHILDREN.items()
    }
    version = TicProposalVersionRead.model_validate(v).model_dump()
    return ProposalVersionDetail.model_validate({**version, **items})


def check_domain(db, did):
    if not db.scalar(
        select(AcademicDomain.id)
        .where(
            AcademicDomain.id == did,
            AcademicDomain.is_active.is_(True),
            AcademicDomain.code != "OTHER",
        )
        .with_for_update(read=True)
    ):
        raise invalid("Elige un dominio académico activo distinto de OTHER.")


def save_items(db, vid, data):
    ids = {}
    for name, model in CHILDREN.items():
        for index, item in enumerate(getattr(data, name), 1):
            values = item.model_dump()
            if "objective_position" in values:
                values["objective_id"] = ids[values.pop("objective_position")]
            row = model(id=uuid4(), version_id=vid, position=index, **values)
            db.add(row)
            if model is Objective:
                ids[index] = row.id
        if model is Objective:
            db.flush()
    db.flush()


def clear_items(db, vid):
    for model in (Component, Result, Reference, Objective):
        db.execute(delete(model).where(model.version_id == vid))


def save(db, actor, pid, data, version_id=None):
    submission = get_submission(db, actor, data.submission_id, edit=True, lock=True)
    case = case_for_edit(db, actor, submission.case_file_id)
    p = get(db, actor, pid)
    if p.case_file_id != case.id:
        raise invalid("La propuesta pertenece a otro expediente.")
    require_eligible(db, p.tic_call_id, case.target_study_plan_id)
    if data.domain_id:
        check_domain(db, data.domain_id)
    ctx = db.get(TicContext, submission.id)
    if not ctx:
        ctx = TicContext(
            submission_id=submission.id,
            case_file_id=case.id,
            tic_call_id=p.tic_call_id,
            student_id=actor,
            study_plan_id=case.target_study_plan_id,
            stage=data.stage,
            profile_missing=True,
            academic_snapshot=snapshot(db, p.tic_call_id, db.get(StudyPlan, case.target_study_plan_id), data.stage),
        )
        db.add(ctx)
        db.flush()
    if ctx.stage != data.stage or ctx.tic_call_id != p.tic_call_id:
        raise invalid("La entrega debe tener una única etapa y convocatoria.")
    fields = data.model_dump(exclude=set(CHILDREN))
    if version_id:
        v = db.scalar(
            versions(pid).where(
                Version.id == version_id,
                Version.submission_id == submission.id,
                Version.submitted_at.is_(None),
            )
        )
        if not v:
            raise missing()
        clear_items(db, v.id)
        for key, value in fields.items():
            setattr(v, key, value)
    else:
        count = db.scalar(
            select(func.count())
            .select_from(Version)
            .where(Version.submission_id == submission.id)
        )
        if count >= (
            configuration(db, p.tic_call_id, case.target_study_plan_id)[
                "required_proposals"
            ]
            if data.stage == "summary"
            else 1
        ):
            raise TicError(
                "delivery_full", "La entrega ya tiene el máximo de propuestas."
            )
        last = db.scalar(versions(pid).limit(1))
        if last and not last.submitted_at:
            raise TicError("draft_exists", "Ya existe un borrador para la propuesta.")
        v = Version(
            proposal_id=p.id,
            case_file_id=case.id,
            tic_call_id=p.tic_call_id,
            version_number=last.version_number + 1 if last else 1,
            **fields,
        )
        db.add(v)
        db.flush()
    save_items(db, v.id, data)
    audit(db, actor, v, "tic.version.updated" if version_id else "tic.version.created")
    return detail(db, v)


def discard(db, actor, pid, vid):
    get(db, actor, pid)
    sid = db.scalar(
        select(Version.submission_id).where(
            Version.id == vid, Version.proposal_id == pid
        )
    )
    if not sid:
        raise missing()
    get_submission(db, actor, sid, edit=True, lock=True)
    v = db.get(Version, vid)
    if not v or v.submitted_at:
        raise missing()
    case_for_edit(db, actor, v.case_file_id)
    active_call(db, v.tic_call_id)
    audit(db, actor, v, "tic.version.removed")
    clear_items(db, vid)
    db.delete(v)
    db.flush()
    if not db.scalar(select(Version.id).where(Version.submission_id == sid)):
        db.delete(db.get(TicContext, sid))


def validate_version(db, v):
    data = detail(db, v)
    values = {
        k: getattr(v, k)
        for k in TicProposalVersionCreate.model_fields.keys() - CHILDREN.keys()
    }
    positions = {o.id: o.position for o in data.specific_objectives}
    for key in CHILDREN:
        values[key] = []
        for item in getattr(data, key):
            row = item.model_dump(
                exclude={"id", "position", "version_id", "objective_id"}
            )
            if hasattr(item, "objective_id"):
                row["objective_position"] = positions[item.objective_id]
            values[key].append(row)
    schema = TicProposalSummarySubmit if v.stage == "summary" else ExtendedSubmit
    try:
        schema.model_validate(values)
    except ValidationError as exc:
        fields = sorted({str(e["loc"][0]) for e in exc.errors() if e["loc"]})
        raise invalid(
            f"Revisa la propuesta {v.proposal_id}. Campos pendientes o inválidos: {', '.join(fields)}."
        ) from None
    check_domain(db, v.domain_id)


def submit(
    db,
    actor,
    sid,
    profile_id,
    *,
    academic_confirmed=False,
    itinerary: int | None = None,
):
    lock_student(db, actor)
    s = get_submission(db, actor, sid, edit=True, lock=True)
    case = case_for_edit(db, actor, s.case_file_id)
    ctx = db.get(TicContext, sid)
    if not ctx:
        raise invalid("Agrega propuestas a esta entrega.")
    require_eligible(db, ctx.tic_call_id, case.target_study_plan_id)
    config = configuration(db, ctx.tic_call_id, ctx.study_plan_id)
    if ctx.academic_snapshot and not (ctx.academic_confirmed_at or academic_confirmed):
        raise invalid("Confirma que los datos académicos corresponden a tus estudios.")
    if config["profile_required"] and not profile_id:
        raise invalid("Esta configuración requiere un perfil académico presentado.")
    previous = db.scalar(
        select(Submission)
        .where(
            Submission.case_file_id == case.id,
            Submission.id != sid,
            Submission.submitted_at.is_not(None),
        )
        .order_by(Submission.submission_number.desc())
        .limit(1)
    )
    if ctx.stage == "extended" and not previous:
        raise TicError(
            "summary_required",
            "La etapa ampliada requiere una entrega de resúmenes aceptada.",
        )
    if previous:
        prior = db.get(TicContext, previous.id)
        correction = (
            previous.review_status == SubmissionStatus.REQUIRES_CORRECTION
            and prior
            and prior.stage == ctx.stage
        )
        advance = (
            previous.review_status == SubmissionStatus.ACCEPTED
            and prior
            and prior.stage == "summary"
            and ctx.stage == "extended"
        )
        if not (correction or advance) or prior.tic_call_id != ctx.tic_call_id:
            raise TicError(
                "delivery_pending", "La entrega anterior no habilita esta presentación."
            )
    if db.scalar(
        select(SubmissionIssue.id).where(
            SubmissionIssue.submission_id == sid,
            SubmissionIssue.is_blocking.is_(True),
            SubmissionIssue.resolved_at.is_(None),
        )
    ):
        raise TicError(
            "delivery_blocked", "Hay observaciones bloqueantes sin resolver."
        )
    rows = list(db.scalars(select(Version).where(Version.submission_id == sid)))
    required = config["required_proposals"] if ctx.stage == "summary" else 1
    if len(rows) != required:
        raise invalid(f"Esta etapa requiere {required} propuesta(s).")
    if ctx.stage == "extended" and not db.scalar(
        select(Version.id).where(
            Version.submission_id == previous.id,
            Version.proposal_id == rows[0].proposal_id,
        )
    ):
        raise invalid(
            "La ampliación debe continuar una propuesta de la entrega anterior."
        )
    for v in rows:
        validate_version(db, v)
    if len({" ".join(v.title.casefold().split()) for v in rows}) != required:
        raise invalid("Las propuestas deben tener títulos distintos.")
    if profile_id:
        profile = db.scalar(
            select(TicAcademicProfile).where(
                TicAcademicProfile.id == profile_id,
                TicAcademicProfile.student_id == actor,
                TicAcademicProfile.tic_call_id == ctx.tic_call_id,
                TicAcademicProfile.study_plan_id == ctx.study_plan_id,
                TicAcademicProfile.survey_version_id == config["survey_version_id"],
                TicAcademicProfile.status == TicProfileStatus.SUBMITTED,
            )
        )
        if not profile:
            raise invalid("Selecciona un perfil vigente del mismo plan y convocatoria.")
        ctx.profile_id = profile.id
        ctx.profile_missing = False
        now = datetime.now(UTC)

    plan = db.get(
        StudyPlan,
        ctx.study_plan_id,
    )

    if plan is None:
        raise invalid(
            "No se encontró el plan de estudios."
        )

    if plan.id != case.target_study_plan_id:
        raise invalid(
            "La malla académica no corresponde "
            "al expediente."
        )

    if ctx.student_id != actor:
        raise invalid(
            "El contexto académico no corresponde "
            "al estudiante."
        )

    curriculum_service = CurriculumContextService(db)

    curriculum_context = (
        curriculum_service.build_agent_context(
            student_id=actor,
            plan_id=plan.id,
            itinerary=itinerary,
            captured_at=now,
        )
    )

    academic_snapshot = snapshot(
        db,
        ctx.tic_call_id,
        plan,
        ctx.stage,
    )

    academic_snapshot.update(
        {
            "verification_status": str(
                curriculum_context.student_verification_status
            ),

            "curriculum_verification_status": str(
                curriculum_context
                .primary_curriculum
                .verification
                .verification_status
            ),

            "curriculum_context": (
                curriculum_context.model_dump(
                    mode="json"
                )
            ),

            "curriculum_context_version": 1,

            "curriculum_captured_at": now.isoformat(),

            "selected_itinerary": itinerary,
        }
    )

    ctx.academic_snapshot = academic_snapshot

    if academic_confirmed:
        ctx.academic_confirmed_at = now
    # Guardar el contexto antes de cerrar la entrega: después es inmutable.
    db.flush()
    for v in rows:
        v.submitted_at = now
    s.submitted_at = s.updated_at = now
    s.review_status = SubmissionStatus.SUBMITTED
    if case.current_status in (
        CaseFileStatus.DRAFT,
        CaseFileStatus.PENDING_INFORMATION,
    ):
        db.add(
            CaseFileStatusHistory(
                case_file_id=case.id,
                previous_status=case.current_status,
                new_status=CaseFileStatus.RECEIVED,
                changed_by=actor,
                reason="Entrega TIC presentada",
            )
        )
        case.current_status = CaseFileStatus.RECEIVED
    case.updated_at = now
    audit(db, actor, s, "tic.delivery.submitted")
    db.flush()
    return s
