"""Configuración por plan; los valores históricos de convocatoria son el respaldo."""

from datetime import UTC, datetime

from sqlalchemy import select

from src.models import (
    RubricVersion,
    RuleVersion,
    TicAcademicProfile,
    TicCall,
    TicCallStudyPlan,
    TicContext,
    TicSurveyVersion,
)

from .common import TicError, audit, invalid


def configuration(db, cid, pid):
    call = db.get(TicCall, cid)
    link = db.get(TicCallStudyPlan, (cid, pid))
    if not call or not link or not link.is_active:
        raise invalid("El plan no está habilitado para esta convocatoria.")
    return {
        "survey_version_id": link.survey_version_id or call.survey_version_id,
        "rubric_version_id": link.rubric_version_id,
        "extended_rubric_version_id": link.extended_rubric_version_id,
        "rule_version_id": link.rule_version_id,
        "required_proposals": link.required_proposals,
        "profile_required": link.profile_required,
    }


def validate_configuration(db, values):
    now = datetime.now(UTC)
    survey = db.get(TicSurveyVersion, values["survey_version_id"])
    if not survey or not survey.published_at or survey.published_at > now:
        raise invalid("Selecciona una versión de encuesta publicada.")
    for key, model in (
        ("rubric_version_id", RubricVersion),
        ("extended_rubric_version_id", RubricVersion),
        ("rule_version_id", RuleVersion),
    ):
        if values[key] is None:
            continue  # Compatibilidad: no inventar reglas para convocatorias existentes.
        row = db.get(model, values[key])
        if not row or row.process_type != "proposal_validation":
            raise invalid("La rúbrica y las reglas deben corresponder a TIC.")
        published = row.published_at if model is RubricVersion else row.approved_at
        if not published or published > now:
            raise invalid("La versión de evaluación debe estar publicada o aprobada.")
        expected_stage = (
            "extended" if key == "extended_rubric_version_id" else "summary"
        )
        if model is RubricVersion and row.stage != expected_stage:
            raise invalid("La rúbrica debe corresponder a la etapa configurada.")


def configure(db, actor, cid, pid, data):
    call = db.get(TicCall, cid, with_for_update=True)
    link = db.get(TicCallStudyPlan, (cid, pid), with_for_update=True)
    if not call or not link:
        raise invalid("Primero habilita el plan en la convocatoria.")
    values = data.model_dump()
    if all(getattr(link, k) == v for k, v in values.items()):
        return link
    if db.scalar(
        select(TicContext.submission_id)
        .where(TicContext.tic_call_id == cid, TicContext.study_plan_id == pid)
        .limit(1)
    ) or db.scalar(
        select(TicAcademicProfile.id)
        .where(
            TicAcademicProfile.tic_call_id == cid,
            TicAcademicProfile.study_plan_id == pid,
        )
        .limit(1)
    ):
        raise TicError(
            "configuration_in_use",
            "La configuración ya tiene solicitudes o respuestas. Crea otra convocatoria.",
        )
    if call.status not in ("draft", "open"):
        raise TicError("call_locked", "La convocatoria no admite configuración.")
    validate_configuration(
        db,
        {
            **values,
            "survey_version_id": values["survey_version_id"] or call.survey_version_id,
        },
    )
    for key, value in values.items():
        setattr(link, key, value)
    audit(db, actor, call, "tic.plan.configured")
    db.flush()
    return link
