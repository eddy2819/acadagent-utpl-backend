from uuid import UUID

from fastapi import APIRouter

from src.api.dependencies import CatalogEditor, CurrentUser, DatabaseSession
from src.api.pagination import DEFAULT_LIMIT, DEFAULT_OFFSET, Limit, Offset
from src.api.v1.routers.tic import Student
from src.models import (
    AcademicProgram,
    DeliveryMode,
    StudyPlan,
)
from src.schemas.academic_context import AcademicContextRead
from src.schemas.academic_program import (
    AcademicProgramCreate,
    AcademicProgramRead,
    AcademicProgramUpdate,
)
from src.schemas.delivery_mode import (
    DeliveryModeCreate,
    DeliveryModeRead,
    DeliveryModeUpdate,
)
from src.schemas.intake import Choice, Draft, PlanQuery, Start
from src.schemas.student_academic_record import (
    StudentAcademicRecordCreate,
    StudentAcademicRecordRead,
    StudentAcademicRecordUpdate,
)
from src.schemas.study_plan import StudyPlanRead
from src.schemas.tic_call import TicCallRead
from src.schemas.tic_call_study_plan import (
    PlanConfiguration,
    TicCallStudyPlanCreate,
    TicCallStudyPlanRead,
    TicCallStudyPlanUpdate,
)
from src.services.academic_catalog import registry as reg
from src.services.proposal_validation import eligibility as el
from src.services.proposal_validation.academic_context import AcademicContextService
from src.services.proposal_validation.common import missing, transaction
from src.services.proposal_validation.configuration import configure
from src.services.proposal_validation.intake import context, start

router = APIRouter(tags=["Contexto académico"])


@router.get("/academic-programs", response_model=list[AcademicProgramRead])
def list_programs(
    db: DatabaseSession,
    user: CurrentUser,
    limit: Limit = DEFAULT_LIMIT,
    offset: Offset = DEFAULT_OFFSET,
):
    return reg.catalog(db, AcademicProgram, limit, offset)


@router.get("/academic-programs/{uid}", response_model=AcademicProgramRead)
def get_program(uid: UUID, db: DatabaseSession, user: CurrentUser):
    row = db.get(AcademicProgram, uid)
    if not row:
        raise missing()
    return row


@router.post("/academic-programs", response_model=AcademicProgramRead, status_code=201)
def create_program(
    data: AcademicProgramCreate, db: DatabaseSession, user: CatalogEditor
):
    with transaction(db):
        return reg.save_catalog(db, user.id, AcademicProgram, data)


@router.patch("/academic-programs/{uid}", response_model=AcademicProgramRead)
def edit_program(
    uid: UUID, data: AcademicProgramUpdate, db: DatabaseSession, user: CatalogEditor
):
    with transaction(db):
        return reg.save_catalog(db, user.id, AcademicProgram, data, uid)


@router.get("/delivery-modes", response_model=list[DeliveryModeRead])
def list_modes(
    db: DatabaseSession,
    user: CurrentUser,
    limit: Limit = DEFAULT_LIMIT,
    offset: Offset = DEFAULT_OFFSET,
):
    return reg.catalog(db, DeliveryMode, limit, offset)


@router.get("/delivery-modes/{uid}", response_model=DeliveryModeRead)
def get_mode(uid: UUID, db: DatabaseSession, user: CurrentUser):
    row = db.get(DeliveryMode, uid)
    if not row:
        raise missing()
    return row


@router.post("/delivery-modes", response_model=DeliveryModeRead, status_code=201)
def create_mode(data: DeliveryModeCreate, db: DatabaseSession, user: CatalogEditor):
    with transaction(db):
        return reg.save_catalog(db, user.id, DeliveryMode, data)


@router.patch("/delivery-modes/{uid}", response_model=DeliveryModeRead)
def edit_mode(
    uid: UUID, data: DeliveryModeUpdate, db: DatabaseSession, user: CatalogEditor
):
    with transaction(db):
        return reg.save_catalog(db, user.id, DeliveryMode, data, uid)


@router.get("/academic-records/me", response_model=list[StudentAcademicRecordRead])
def my_records(
    db: DatabaseSession,
    user: Student,
    limit: Limit = DEFAULT_LIMIT,
    offset: Offset = DEFAULT_OFFSET,
):
    return db.scalars(reg.records(db, user.id).offset(offset).limit(limit)).all()


@router.post(
    "/academic-records", response_model=StudentAcademicRecordRead, status_code=201
)
def declare(data: StudentAcademicRecordCreate, db: DatabaseSession, user: Student):
    with transaction(db):
        return reg.save_record(db, user.id, data)


@router.patch("/academic-records/{uid}", response_model=StudentAcademicRecordRead)
def edit_record(
    uid: UUID, data: StudentAcademicRecordUpdate, db: DatabaseSession, user: Student
):
    with transaction(db):
        return reg.save_record(db, user.id, data, uid)


@router.post("/academic-records/{uid}/verify", response_model=StudentAcademicRecordRead)
def verify_record(uid: UUID, db: DatabaseSession, user: CatalogEditor):
    with transaction(db):
        return reg.verify_record(db, user.id, uid)


@router.post("/study-plans/resolve", response_model=Choice)
def resolve_plan(data: PlanQuery, db: DatabaseSession, user: CurrentUser):
    return el.resolve(db, data)


@router.get("/tic/calls/available", response_model=list[TicCallRead])
def available_calls(
    study_plan_id: UUID,
    db: DatabaseSession,
    user: Student,
    limit: Limit = DEFAULT_LIMIT,
    offset: Offset = DEFAULT_OFFSET,
):
    return db.scalars(el.available(study_plan_id).offset(offset).limit(limit)).all()


@router.get("/tic/calls/{cid}/study-plans", response_model=list[StudyPlanRead])
def call_plans(
    cid: UUID,
    db: DatabaseSession,
    user: CurrentUser,
    program_id: UUID | None = None,
    delivery_mode_id: UUID | None = None,
    limit: Limit = DEFAULT_LIMIT,
    offset: Offset = DEFAULT_OFFSET,
):
    stmt = el.plans_for_call(cid)
    if program_id:
        stmt = stmt.where(StudyPlan.program_id == program_id)
    if delivery_mode_id:
        stmt = stmt.where(StudyPlan.delivery_mode_id == delivery_mode_id)
    return db.scalars(stmt.order_by(StudyPlan.id).offset(offset).limit(limit)).all()


@router.post(
    "/tic/calls/{cid}/study-plans", response_model=TicCallStudyPlanRead, status_code=201
)
def enable_plan(
    cid: UUID, data: TicCallStudyPlanCreate, db: DatabaseSession, user: CatalogEditor
):
    with transaction(db):
        el.set_link(db, user.id, cid, data.study_plan_id, True, create=True)
        return configure(
            db,
            user.id,
            cid,
            data.study_plan_id,
            PlanConfiguration.model_validate(
                data.model_dump(exclude={"study_plan_id"})
            ),
        )


@router.put(
    "/tic/calls/{cid}/study-plans/{pid}/configuration",
    response_model=TicCallStudyPlanRead,
)
def configure_plan(
    cid: UUID,
    pid: UUID,
    data: PlanConfiguration,
    db: DatabaseSession,
    user: CatalogEditor,
):
    with transaction(db):
        return configure(db, user.id, cid, pid, data)


@router.get("/tic/academic-context", response_model=AcademicContextRead)
def academic_context(
    db: DatabaseSession,
    user: Student,
    program_id: UUID | None = None,
    modality_id: UUID | None = None,
    study_plan_id: UUID | None = None,
    call_id: UUID | None = None,
):
    return AcademicContextService(db).resolve(
        user.id, program_id, modality_id, study_plan_id, call_id
    )


@router.patch("/tic/calls/{cid}/study-plans/{pid}", response_model=TicCallStudyPlanRead)
def change_link(
    cid: UUID,
    pid: UUID,
    data: TicCallStudyPlanUpdate,
    db: DatabaseSession,
    user: CatalogEditor,
):
    with transaction(db):
        return el.set_link(db, user.id, cid, pid, data.is_active, create=False)


@router.get("/tic/context/me")
def my_context(db: DatabaseSession, user: Student, study_plan_id: UUID | None = None):
    return context(db, user.id, study_plan_id)


@router.post("/tic/start", response_model=Draft)
def start_draft(data: Start, db: DatabaseSession, user: Student):
    with transaction(db):
        return start(db, user.id, data)
