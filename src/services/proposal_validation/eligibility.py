from datetime import UTC, datetime

from sqlalchemy import select

from src.enums import TicCallStatus
from src.models import AcademicPeriod, StudyPlan, TicCall, TicSurveyVersion
from src.models import TicCallStudyPlan as Link
from src.schemas.intake import Choice
from src.services.academic_catalog.registry import enabled_plans

from .common import TicError, active_call, audit, invalid, missing
from .configuration import configuration, validate_configuration


def set_link(db, actor, cid, pid, active, *, create):
    call = db.get(TicCall, cid, with_for_update=True)
    if not call:
        raise missing()
    if call.status not in (TicCallStatus.DRAFT, TicCallStatus.OPEN):
        raise TicError("call_locked", "Convocatoria cerrada o cancelada.")
    if active and not db.scalar(enabled_plans().where(StudyPlan.id == pid)):
        raise invalid("Plan no disponible.")
    row = db.get(Link, (cid, pid))
    if create:
        if row:
            raise TicError("plan_exists", "El plan ya está asociado.")
        row = Link(tic_call_id=cid, study_plan_id=pid)
        db.add(row)
    elif not row:
        raise missing()
    row.is_active = active
    audit(db, actor, call, "tic.plan.enabled" if active else "tic.plan.disabled")
    db.flush()
    return row


def plans_for_call(cid):
    return (
        enabled_plans()
        .join(Link, Link.study_plan_id == StudyPlan.id)
        .where(Link.tic_call_id == cid, Link.is_active.is_(True))
    )


def require_eligible(db, cid, pid):
    call = active_call(db, cid)
    if not db.scalar(
        plans_for_call(cid)
        .where(StudyPlan.id == pid)
        .with_for_update(read=True, of=(Link, StudyPlan))
    ):
        raise TicError(
            "plan_not_enabled", "El plan no está habilitado para esta convocatoria."
        )
    validate_configuration(db, configuration(db, cid, pid))
    return call


def available(pid):
    now = datetime.now(UTC)
    plans = enabled_plans().with_only_columns(StudyPlan.id).where(StudyPlan.id == pid)
    return (
        select(TicCall)
        .join(Link, Link.tic_call_id == TicCall.id)
        .join(AcademicPeriod, AcademicPeriod.id == TicCall.academic_period_id)
        .join(TicSurveyVersion, TicSurveyVersion.id == TicCall.survey_version_id)
        .where(
            Link.study_plan_id.in_(plans),
            Link.is_active.is_(True),
            TicCall.status == TicCallStatus.OPEN,
            TicCall.opens_at <= now,
            TicCall.closes_at > now,
            AcademicPeriod.is_active.is_(True),
            TicSurveyVersion.published_at.is_not(None),
        )
        .order_by(TicCall.closes_at, TicCall.id)
    )


def resolve(db, q):
    stmt = plans_for_call(q.call_id) if q.call_id else enabled_plans()
    stmt = stmt.where(StudyPlan.program_id == q.program_id)
    if q.delivery_mode_id:
        stmt = stmt.where(StudyPlan.delivery_mode_id == q.delivery_mode_id)
    if q.admission_period_id:
        period = db.get(AcademicPeriod, q.admission_period_id)
        if not period:
            raise invalid("Período desconocido.")
        # Los intervalos de admisión describen cohortes por fecha inicial.
        start = period.start_date
        stmt = stmt.where(
            (StudyPlan.admission_from.is_(None)) | (StudyPlan.admission_from <= start),
            (StudyPlan.admission_until.is_(None))
            | (StudyPlan.admission_until >= start),
        )
    rows = db.scalars(stmt.order_by(StudyPlan.valid_from.desc(), StudyPlan.id)).all()
    ids = [r.id for r in rows]
    if not rows:
        return Choice(result="none", candidates=[])
    if len(rows) > 1:
        return Choice(result="multiple", candidates=ids)
    if (
        not q.admission_period_id
        or not rows[0].admission_from
        or not rows[0].delivery_mode_id
    ):
        return Choice(result="incomplete", candidates=ids)
    return Choice(result="single", candidates=ids, suggested_id=ids[0])
