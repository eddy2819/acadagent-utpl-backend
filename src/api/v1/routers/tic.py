from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select

from src.api.dependencies import CatalogEditor, CurrentUser, DatabaseSession
from src.api.pagination import DEFAULT_LIMIT, DEFAULT_OFFSET, Limit, Offset
from src.enums import TicCallStatus, UserRole
from src.models import (
    AcademicDomain,
    AcademicPeriod,
    TicAcademicProfile,
    TicCall,
    TicContext,
    TicProposal,
    TicProposalVersion,
    TicSurveyVersion,
    User,
)
from src.schemas.academic_domain import AcademicDomainRead
from src.schemas.academic_period import AcademicPeriodCreate, AcademicPeriodRead
from src.schemas.submission import SubmissionRead
from src.schemas.tic_academic_profile import (
    TicAcademicProfileCreate,
    TicAcademicProfileRead,
)
from src.schemas.tic_call import TicCallCreate, TicCallRead
from src.schemas.tic_proposal import TicProposalCreate, TicProposalRead
from src.schemas.tic_proposal_version import (
    TicProposalVersionCreate,
    TicProposalVersionRead,
)
from src.schemas.tic_survey_version import TicSurveyVersionCreate, TicSurveyVersionRead
from src.schemas.tic_workflow import (
    DeliveryDetail,
    ProfileDetail,
    ProfilePatch,
    ProposalVersionDetail,
    SubmitDelivery,
)
from src.services.auth.service import user_has_role
from src.services.proposal_validation import profiles, proposals
from src.services.proposal_validation.common import (
    TicError,
    audit,
    invalid,
    missing,
    transaction,
)
from src.services.proposal_validation.configuration import configuration
from src.services.submissions.service import get_submission
from src.schemas.curriculum_context import (
    StudentCurriculumContextRead,
    SubmissionCurriculumContextRead,
)

from src.services.proposal_validation.curriculum_context import (
    CurriculumContextService,
)


router = APIRouter(tags=["TIC"])


def require_student(user: CurrentUser):
    if not user_has_role(user, UserRole.STUDENT.value):
        raise TicError("student_required", "Necesitas el rol de estudiante.", 403)
    return user


Student = Annotated[User, Depends(require_student)]


def insert(db, user, row):
    db.add(row)
    db.flush()
    audit(db, user.id, row, "tic.catalog.created")
    return row


@router.get("/academic-domains", response_model=list[AcademicDomainRead])
def domains(
    db: DatabaseSession,
    user: CurrentUser,
    limit: Limit = DEFAULT_LIMIT,
    offset: Offset = DEFAULT_OFFSET,
):
    return db.scalars(
        select(AcademicDomain)
        .where(AcademicDomain.is_active.is_(True))
        .order_by(AcademicDomain.code)
        .offset(offset)
        .limit(limit)
    ).all()


@router.get("/academic-periods", response_model=list[AcademicPeriodRead])
def periods(
    db: DatabaseSession,
    user: CurrentUser,
    limit: Limit = DEFAULT_LIMIT,
    offset: Offset = DEFAULT_OFFSET,
):
    return db.scalars(
        select(AcademicPeriod)
        .order_by(AcademicPeriod.start_date.desc(), AcademicPeriod.id)
        .offset(offset)
        .limit(limit)
    ).all()


@router.post("/academic-periods", response_model=AcademicPeriodRead, status_code=201)
def create_period(data: AcademicPeriodCreate, db: DatabaseSession, user: CatalogEditor):
    with transaction(db):
        return insert(db, user, AcademicPeriod(**data.model_dump()))


@router.post("/tic/surveys", response_model=TicSurveyVersionRead, status_code=201)
def create_survey(
    data: TicSurveyVersionCreate, db: DatabaseSession, user: CatalogEditor
):
    profiles.check_definition(data.question_definition)
    with transaction(db):
        return insert(db, user, TicSurveyVersion(**data.model_dump(mode="json")))


@router.get("/tic/surveys", response_model=list[TicSurveyVersionRead])
def surveys(
    db: DatabaseSession,
    user: CatalogEditor,
    limit: Limit = DEFAULT_LIMIT,
    offset: Offset = DEFAULT_OFFSET,
):
    return db.scalars(
        select(TicSurveyVersion)
        .order_by(TicSurveyVersion.code, TicSurveyVersion.version.desc())
        .offset(offset)
        .limit(limit)
    ).all()


@router.post("/tic/surveys/{survey_id}/publish", response_model=TicSurveyVersionRead)
def publish(survey_id: UUID, db: DatabaseSession, user: CatalogEditor):
    with transaction(db):
        survey = db.get(TicSurveyVersion, survey_id, with_for_update=True)
        if not survey:
            raise missing()
        if survey.published_at:
            raise TicError("already_published", "La encuesta ya está publicada.")
        profiles.check_definition(
            TicSurveyVersionRead.model_validate(survey).question_definition
        )
        survey.published_at = datetime.now(UTC)
        audit(db, user.id, survey, "tic.survey.published")
        return survey


@router.post("/tic/calls", response_model=TicCallRead, status_code=201)
def create_call(data: TicCallCreate, db: DatabaseSession, user: CatalogEditor):
    with transaction(db):
        period = db.get(AcademicPeriod, data.academic_period_id)
        survey = db.get(TicSurveyVersion, data.survey_version_id)
        if not period or not period.is_active or not survey or not survey.published_at:
            raise invalid("Selecciona un período activo y una encuesta publicada.")
        if not data.opens_at or not data.closes_at:
            raise invalid("Indica las fechas de apertura y cierre.")
        return insert(db, user, TicCall(**data.model_dump()))


def transition(db, user, call_id, source, target):
    with transaction(db):
        call = db.get(TicCall, call_id, with_for_update=True)
        if not call:
            raise missing()
        if call.status != source:
            raise TicError("invalid_transition", "Estado de convocatoria incompatible.")
        if target == TicCallStatus.OPEN and (
            not call.opens_at
            or not call.closes_at
            or call.closes_at <= datetime.now(UTC)
        ):
            raise invalid("La convocatoria necesita fechas válidas y un cierre futuro.")
        call.status = target
        audit(db, user.id, call, "tic.call." + target.value)
        return call


@router.post("/tic/calls/{call_id}/open", response_model=TicCallRead)
def open_call(call_id: UUID, db: DatabaseSession, user: CatalogEditor):
    return transition(db, user, call_id, TicCallStatus.DRAFT, TicCallStatus.OPEN)


@router.post("/tic/calls/{call_id}/close", response_model=TicCallRead)
def close_call(call_id: UUID, db: DatabaseSession, user: CatalogEditor):
    return transition(db, user, call_id, TicCallStatus.OPEN, TicCallStatus.CLOSED)


@router.get("/tic/calls", response_model=list[TicCallRead])
def calls(
    db: DatabaseSession,
    user: CurrentUser,
    limit: Limit = DEFAULT_LIMIT,
    offset: Offset = DEFAULT_OFFSET,
):
    query = select(TicCall)
    if not any(
        user_has_role(user, r.value)
        for r in (UserRole.SYSTEM_ADMIN, UserRole.SECRETARY)
    ):
        query = query.where(
            TicCall.status.in_([TicCallStatus.OPEN, TicCallStatus.CLOSED])
        )
    return db.scalars(
        query.order_by(TicCall.created_at.desc(), TicCall.id)
        .offset(offset)
        .limit(limit)
    ).all()


@router.get("/tic/calls/{call_id}/survey", response_model=TicSurveyVersionRead)
def survey_for_call(
    call_id: UUID,
    db: DatabaseSession,
    user: CurrentUser,
    study_plan_id: UUID | None = None,
):
    if study_plan_id:
        call = db.get(TicCall, call_id)
        if not call or call.status not in (TicCallStatus.OPEN, TicCallStatus.CLOSED):
            raise missing()
        config = configuration(db, call_id, study_plan_id)
        survey = db.get(TicSurveyVersion, config["survey_version_id"])
        if not survey or not survey.published_at:
            raise missing()
        return survey
    survey = db.scalar(
        select(TicSurveyVersion)
        .join(TicCall)
        .where(
            TicCall.id == call_id,
            TicCall.status.in_([TicCallStatus.OPEN, TicCallStatus.CLOSED]),
            TicSurveyVersion.published_at.is_not(None),
        )
    )
    if not survey:
        raise missing()
    return survey


@router.post("/tic/profiles", response_model=ProfileDetail, status_code=201)
def create_profile(data: TicAcademicProfileCreate, db: DatabaseSession, user: Student):
    with transaction(db):
        return profiles.create(db, user.id, data)


@router.get("/tic/profiles/me", response_model=list[TicAcademicProfileRead])
def my_profiles(
    db: DatabaseSession,
    user: Student,
    limit: Limit = DEFAULT_LIMIT,
    offset: Offset = DEFAULT_OFFSET,
):
    return db.scalars(
        select(TicAcademicProfile)
        .where(TicAcademicProfile.student_id == user.id)
        .order_by(TicAcademicProfile.created_at.desc(), TicAcademicProfile.id)
        .offset(offset)
        .limit(limit)
    ).all()


@router.get("/tic/profiles/{pid}", response_model=ProfileDetail)
def read_profile(pid: UUID, db: DatabaseSession, user: Student):
    return profiles.detail(db, profiles.owned(db, user.id, pid))


@router.patch("/tic/profiles/{pid}", response_model=ProfileDetail)
def edit_profile(pid: UUID, data: ProfilePatch, db: DatabaseSession, user: Student):
    with transaction(db):
        return profiles.update(db, user.id, pid, data)


@router.post("/tic/profiles/{pid}/submit", response_model=ProfileDetail)
def submit_profile(pid: UUID, db: DatabaseSession, user: Student):
    with transaction(db):
        return profiles.update(db, user.id, pid)


@router.post(
    "/tic/profiles/{pid}/versions", response_model=ProfileDetail, status_code=201
)
def correct_profile(pid: UUID, db: DatabaseSession, user: Student):
    with transaction(db):
        return profiles.create(db, user.id, source_id=pid)


@router.get("/tic/profiles/{pid}/history", response_model=list[TicAcademicProfileRead])
def profile_history(
    pid: UUID,
    db: DatabaseSession,
    user: Student,
    limit: Limit = DEFAULT_LIMIT,
    offset: Offset = DEFAULT_OFFSET,
):
    p = profiles.owned(db, user.id, pid)
    return db.scalars(
        profiles.history(user.id, p.tic_call_id, p.study_plan_id)
        .offset(offset)
        .limit(limit)
    ).all()


@router.post("/tic/proposals", response_model=TicProposalRead, status_code=201)
def create_proposal(data: TicProposalCreate, db: DatabaseSession, user: Student):
    with transaction(db):
        return proposals.create(db, user.id, data)


@router.get("/tic/proposals", response_model=list[TicProposalRead])
def my_proposals(
    db: DatabaseSession,
    user: Student,
    case_file_id: UUID | None = None,
    limit: Limit = DEFAULT_LIMIT,
    offset: Offset = DEFAULT_OFFSET,
):
    query = proposals.owned(user.id)
    if case_file_id:
        query = query.where(TicProposal.case_file_id == case_file_id)
    return db.scalars(
        query.order_by(TicProposal.created_at.desc(), TicProposal.id)
        .offset(offset)
        .limit(limit)
    ).all()


@router.get("/tic/proposals/{pid}", response_model=TicProposalRead)
def read_proposal(pid: UUID, db: DatabaseSession, user: Student):
    return proposals.get(db, user.id, pid)


@router.get(
    "/tic/proposals/{pid}/versions", response_model=list[TicProposalVersionRead]
)
def list_versions(
    pid: UUID,
    db: DatabaseSession,
    user: Student,
    limit: Limit = DEFAULT_LIMIT,
    offset: Offset = DEFAULT_OFFSET,
):
    proposals.get(db, user.id, pid)
    return db.scalars(proposals.versions(pid).offset(offset).limit(limit)).all()


@router.get("/tic/proposals/{pid}/versions/{vid}", response_model=ProposalVersionDetail)
def read_version(pid: UUID, vid: UUID, db: DatabaseSession, user: Student):
    proposals.get(db, user.id, pid)
    return proposals.detail(
        db, db.scalar(proposals.versions(pid).where(TicProposalVersion.id == vid))
    )


@router.post(
    "/tic/proposals/{pid}/versions",
    response_model=ProposalVersionDetail,
    status_code=201,
)
def create_version(
    pid: UUID, data: TicProposalVersionCreate, db: DatabaseSession, user: Student
):
    with transaction(db):
        return proposals.save(db, user.id, pid, data)


@router.put("/tic/proposals/{pid}/versions/{vid}", response_model=ProposalVersionDetail)
def replace_version(
    pid: UUID,
    vid: UUID,
    data: TicProposalVersionCreate,
    db: DatabaseSession,
    user: Student,
):
    """Reemplaza todo el borrador, incluidas sus listas."""
    with transaction(db):
        return proposals.save(db, user.id, pid, data, vid)


@router.delete("/tic/proposals/{pid}/versions/{vid}", status_code=204)
def delete_version(pid: UUID, vid: UUID, db: DatabaseSession, user: Student):
    with transaction(db):
        proposals.discard(db, user.id, pid, vid)


@router.post("/submissions/{submission_id}/submit", response_model=SubmissionRead)
def submit_delivery(
    submission_id: UUID,
    db: DatabaseSession,
    user: Student,
    data: SubmitDelivery | None = None,
):
    """Presenta la entrega TIC y congela sus versiones y adjuntos."""
    with transaction(db):
                return proposals.submit(
            db,
            user.id,
            submission_id,

            data.profile_id if data else None,

            academic_confirmed=(
                data.academic_confirmed
                if data
                else False
            ),

            # pyrefly: ignore[unexpected-keyword]
            itinerary=(
                data.itinerary
                if data
                else None
            ),
        )


@router.get("/submissions/{submission_id}/tic", response_model=DeliveryDetail)
def delivery_detail(submission_id: UUID, db: DatabaseSession, user: Student):
    """Consulta el contexto de la entrega. Los PDF se listan en /documents."""
    submission = get_submission(db, user.id, submission_id)
    context = db.get(TicContext, submission_id)
    if not context:
        raise missing()
    versions = db.scalars(
        select(TicProposalVersion)
        .where(TicProposalVersion.submission_id == submission_id)
        .order_by(TicProposalVersion.created_at, TicProposalVersion.id)
    ).all()
    return DeliveryDetail(
        submission=submission,
        tic_call_id=context.tic_call_id,
        stage=context.stage,
        profile_id=context.profile_id,
        profile_missing=context.profile_missing,
        academic_snapshot=context.academic_snapshot,
        academic_confirmed_at=context.academic_confirmed_at,
        versions=versions,
    )


@router.get(
    "/tic/curriculum-context/me",
    response_model=StudentCurriculumContextRead,
    summary="Consultar contexto curricular del estudiante",
)
def get_student_curriculum_context(
    db: DatabaseSession,
    user: Student,
    study_plan_id: UUID | None = None,
    itinerary: int | None = None,
) -> StudentCurriculumContextRead:
    service = CurriculumContextService(db)

    return service.student_context(
        student_id=user.id,
        plan_id=study_plan_id,
        itinerary=itinerary,
    )


@router.get(
    "/submissions/{submission_id}/curriculum-context",
    response_model=SubmissionCurriculumContextRead,
    summary="Consultar contexto curricular histórico",
)
def get_submission_curriculum_context(
    submission_id: UUID,
    db: DatabaseSession,
    user: Student,
) -> SubmissionCurriculumContextRead:
    service = CurriculumContextService(db)

    return service.submission_context(
        student_id=user.id,
        submission_id=submission_id,
    )
