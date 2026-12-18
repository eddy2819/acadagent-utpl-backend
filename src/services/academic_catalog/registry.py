from datetime import UTC, datetime

from sqlalchemy import select

from src.enums import AcademicVerificationStatus
from src.models import AcademicPeriod, AcademicProgram, DeliveryMode, StudyPlan
from src.models import StudentAcademicRecord as Record
from src.services.proposal_validation.common import TicError, audit, invalid, missing


def catalog(db, model, limit, offset, include_inactive=False):
    stmt = select(model)
    if not include_inactive:
        stmt = stmt.where(model.is_active.is_(True))
    return db.scalars(
        stmt.order_by(model.name, model.id).offset(offset).limit(limit)
    ).all()


def save_catalog(db, actor, model, data, uid=None):
    if uid is None:
        row = model(**data.model_dump())
        db.add(row)
    else:
        row = db.get(model, uid, with_for_update=True)
        if row is None:
            raise missing()
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(row, field, value)
    db.flush()
    audit(db, actor, row, "catalog.updated" if uid else "catalog.created")
    return row


def enabled_plans():
    return (
        select(StudyPlan)
        .join(StudyPlan.program)
        .outerjoin(StudyPlan.mode)
        .where(
            StudyPlan.is_active.is_(True),
            AcademicProgram.is_active.is_(True),
            (StudyPlan.delivery_mode_id.is_(None)) | DeliveryMode.is_active.is_(True),
        )
    )


def check_record(db, plan_id, cycle, period_id):
    plan = db.scalar(enabled_plans().where(StudyPlan.id == plan_id))
    if not plan:
        raise invalid("Plan inactivo o inexistente.")
    if cycle and plan.cycle_count and cycle > plan.cycle_count:
        raise invalid("El ciclo supera el máximo de la malla.")
    if period_id and not db.get(AcademicPeriod, period_id):
        raise invalid("Período de ingreso inexistente.")
    return plan


def records(db, actor):
    return (
        select(Record)
        .where(Record.student_id == actor)
        .order_by(Record.is_primary.desc(), Record.created_at.desc(), Record.id)
    )


def save_record(db, actor, data, record_id=None):
    from src.services.proposal_validation.profiles import lock_student

    lock_student(db, actor)
    if record_id:
        row = db.scalar(
            records(db, actor).where(Record.id == record_id).with_for_update()
        )
        if row is None:
            raise missing()
        if (
            row.verification_status == AcademicVerificationStatus.VERIFIED
            or row.status.value != "active"
        ):
            raise TicError(
                "record_locked",
                "La trayectoria verificada o histórica requiere revisión administrativa.",
            )
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(row, field, value)
    else:
        row = Record(student_id=actor, **data.model_dump())
    with db.no_autoflush:
        check_record(db, row.study_plan_id, row.current_cycle, row.admission_period_id)
    db.add(row)
    db.flush()
    audit(
        db,
        actor,
        row,
        "academic_record.updated" if record_id else "academic_record.declared",
    )
    return row


def verify_record(db, actor, uid):
    row = db.get(Record, uid, with_for_update=True)
    if not row:
        raise missing()
    if row.student_id == actor:
        raise TicError(
            "self_verification", "No puedes verificar tu propia trayectoria.", 403
        )
    if row.verification_status == AcademicVerificationStatus.VERIFIED:
        return row
    if row.status.value != "active":
        raise invalid("Trayectoria histórica.")
    check_record(db, row.study_plan_id, row.current_cycle, row.admission_period_id)
    row.verification_status = AcademicVerificationStatus.VERIFIED
    row.verified_by = actor
    row.verified_at = datetime.now(UTC)
    audit(db, actor, row, "academic_record.verified")
    return row
