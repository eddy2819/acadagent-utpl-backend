from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import delete, select

from src.enums import ProfileDomainUsage
from src.enums import TicProfileStatus as Status
from src.models import AcademicDomain, StudyPlan, TicSurveyVersion, User
from src.models import TicAcademicProfile as Profile
from src.models import TicProfileDomain as Domain
from src.models import TicRestrictedAnswer as Private
from src.schemas.tic_academic_profile import AcademicAnswersV1, TicAcademicProfileRead
from src.schemas.tic_profile_domain import TicProfileDomainCreate
from src.schemas.tic_restricted_answer import TicRestrictedAnswerCreate
from src.schemas.tic_survey_version import SurveyDefinition
from src.schemas.tic_workflow import ProfileDetail
from src.services.tic_surveys.validator import validate_survey_answers

from .common import TicError, audit, invalid, missing
from .configuration import configuration
from .eligibility import require_eligible
from .privacy import KEY_VERSION, decrypt, encrypt

DOMAIN_FIELDS = {
    ProfileDomainUsage.PREVIOUS_EXPERIENCE: "experience_domains",
    ProfileDomainUsage.PROPOSAL_INTEREST: "proposal_domains",
}


def check_definition(definition):
    private = set(TicRestrictedAnswerCreate.model_fields)
    public = set(AcademicAnswersV1.model_fields)
    fields = public | private | set(DOMAIN_FIELDS.values())
    schema = {
        **AcademicAnswersV1.model_json_schema()["properties"],
        **TicRestrictedAnswerCreate.model_json_schema()["properties"],
    }
    codes = set()
    for section in definition.sections:
        for question in section.questions:
            code = question.code
            codes.add(code)
            if code not in fields or question.restricted != (code in private):
                raise invalid(
                    f"Campo o clasificación de privacidad incompatible para {code}."
                )
            if code in schema:
                spec = next(t for t in schema[code]["anyOf"] if t["type"] != "null")
                types = {
                    "boolean": {"boolean"},
                    "array": {"multi_select"},
                    "string": {"text", "long_text", "single_select"},
                }
                if question.type.value not in types[spec["type"]] or question.catalog:
                    raise invalid(f"Tipo de pregunta incompatible para {code}.")
                if "enum" in spec and (
                    not question.options
                    or any(o.code not in spec["enum"] for o in question.options)
                ):
                    raise invalid(f"Revisa las opciones permitidas para {code}.")
            if code in DOMAIN_FIELDS.values() and (
                question.catalog != "academic_domains"
                or question.type.value != "multi_select"
            ):
                raise invalid(
                    "Los dominios requieren selección múltiple del catálogo académico."
                )
    if not codes & public:
        raise invalid("La encuesta requiere al menos una pregunta académica.")


def lock_student(db, actor):
    db.scalar(select(User.id).where(User.id == actor).with_for_update(of=User))


def owned(db, actor, pid):
    profile = db.scalar(
        select(Profile).where(Profile.id == pid, Profile.student_id == actor)
    )
    if not profile:
        raise missing()
    return profile


def history(actor, call_id, study_plan_id=None):
    stmt = select(Profile).where(
        Profile.student_id == actor, Profile.tic_call_id == call_id
    )
    if study_plan_id is not None:
        stmt = stmt.where(Profile.study_plan_id == study_plan_id)
    return stmt.order_by(Profile.version_number.desc())


def domains(db, pid):
    return list(
        db.scalars(
            select(Domain)
            .where(Domain.profile_id == pid)
            .order_by(Domain.usage_type, Domain.domain_id)
        )
    )


def detail(db, p):
    return ProfileDetail(
        **TicAcademicProfileRead.model_validate(p).model_dump(),
        domains=domains(db, p.id),
        has_restricted_answers=db.get(Private, p.id) is not None,
    )


def save_private(db, pid, data):
    row = db.get(Private, pid)
    if data:
        if not row:
            row = Private(profile_id=pid)
            db.add(row)
        row.key_version = KEY_VERSION
        row.protected_answers = encrypt(pid, data)
    elif row:
        db.delete(row)


def replace_domains(db, pid, items):
    if len({(d.domain_id, d.usage_type) for d in items}) != len(items):
        raise invalid("Hay dominios repetidos para el mismo uso.")
    db.execute(delete(Domain).where(Domain.profile_id == pid))
    db.add_all([Domain(profile_id=pid, **item.model_dump()) for item in items])


def validate(db, p, submitting=False):
    definition = SurveyDefinition.model_validate(
        db.get(TicSurveyVersion, p.survey_version_id).question_definition
    )
    check_definition(definition)
    answers = dict(p.academic_answers)
    if submitting and not answers:
        raise invalid("Completa las respuestas académicas.")
    private = db.get(Private, p.id)
    if private:
        answers.update(decrypt(private))
    catalog = dict(
        db.execute(
            select(AcademicDomain.id, AcademicDomain.code).where(
                AcademicDomain.is_active.is_(True)
            )
        ).all()
    )
    for d in domains(db, p.id):
        code = catalog.get(d.domain_id)
        if not code or (code == "OTHER") != bool(d.other_detail):
            raise invalid("Revisa el dominio y el detalle de la opción OTHER.")
        answers.setdefault(DOMAIN_FIELDS[d.usage_type], []).append(code)
    try:
        validate_survey_answers(
            definition,
            answers,
            catalogs={"academic_domains": set(catalog.values())},
            submitting=submitting,
        )
    except ValueError as exc:
        raise invalid(str(exc)) from None


def create(db, actor, data=None, source_id=None):
    lock_student(db, actor)
    source = owned(db, actor, source_id) if source_id else None
    if source and source.status != Status.SUBMITTED:
        raise TicError("profile_not_current", "Selecciona el perfil vigente.")
    base = source or data
    if base is None:
        raise invalid("Indica los datos del perfil o un perfil de origen.")
    call = require_eligible(db, base.tic_call_id, base.study_plan_id)
    if not db.get(StudyPlan, base.study_plan_id):
        raise invalid("Plan de estudios inexistente.")
    latest = db.scalar(history(actor, call.id, base.study_plan_id).limit(1))
    if latest and (not source or latest.id != source.id):
        raise TicError("profile_exists", "Utiliza el perfil actual o su borrador.")
    p = Profile(
        id=uuid4(),
        student_id=actor,
        tic_call_id=call.id,
        survey_version_id=configuration(db, call.id, base.study_plan_id)[
            "survey_version_id"
        ],
        study_plan_id=base.study_plan_id,
        version_number=source.version_number + 1 if source else 1,
        status=Status.DRAFT,
        academic_answers=dict(source.academic_answers) if source else {},
    )
    db.add(p)
    db.flush()
    if source:
        replace_domains(
            db,
            p.id,
            [
                TicProfileDomainCreate.model_validate(d, from_attributes=True)
                for d in domains(db, source.id)
            ],
        )
        private = db.get(Private, source.id)
        if private:
            save_private(db, p.id, decrypt(private))
    audit(db, actor, p, "tic.profile.created")
    db.flush()
    return detail(db, p)


def update(db, actor, pid, patch=None):
    lock_student(db, actor)
    p = owned(db, actor, pid)
    if p.status != Status.DRAFT:
        raise TicError("profile_locked", "El perfil presentado es inmutable.")
    require_eligible(db, p.tic_call_id, p.study_plan_id)
    if patch:
        if patch.academic_answers is not None:
            p.academic_answers = AcademicAnswersV1.model_validate(
                {
                    **p.academic_answers,
                    **patch.academic_answers.model_dump(exclude_unset=True),
                }
            ).to_storage()
        if patch.domains is not None:
            replace_domains(db, p.id, patch.domains)
        if patch.restricted_answers is not None:
            row = db.get(Private, p.id)
            changes = patch.restricted_answers.model_dump(exclude_unset=True)
            values = {**(decrypt(row) if row else {}), **changes}
            save_private(db, p.id, {k: v for k, v in values.items() if v is not None})
        db.flush()
    validate(db, p, submitting=patch is None)
    p.updated_at = datetime.now(UTC)
    if patch is None:
        old = db.scalar(
            history(actor, p.tic_call_id, p.study_plan_id).where(
                Profile.status == Status.SUBMITTED
            )
        )
        if old:
            old.status = Status.SUPERSEDED
            db.flush()
        p.status = Status.SUBMITTED
        p.submitted_at = p.updated_at
    audit(db, actor, p, "tic.profile.updated" if patch else "tic.profile.submitted")
    db.flush()
    return detail(db, p)
