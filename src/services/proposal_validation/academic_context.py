"""Lectura local sin inferir una matrícula a partir de convocatorias."""

from sqlalchemy import func, select

from src.enums import TicProfileStatus
from src.models import StudyPlanCourse, TicAcademicProfile, TicSurveyVersion
from src.schemas.academic_context import (
    AcademicContextRead,
    AcademicOption,
    AcademicSelection,
)
from src.services.academic_catalog.registry import enabled_plans

from .configuration import configuration
from .eligibility import available
from src.enums import CurriculumVerificationState

from src.services.proposal_validation.curriculum_context import (
    CurriculumContextService,
)


def choose(options, requested, field, invalidated):
    # Los identificadores obsoletos se limpian para que el cliente recalcule dependencias.
    selected = next((o.id for o in options if o.id == requested), None)
    if requested and selected is None:
        invalidated.append(field)
    auto = selected is None and len(options) == 1
    return AcademicSelection(
        options=options,
        selected_id=options[0].id if auto else selected,
        auto_selected=auto,
    )


def curriculum(db, plan):
    count, credits, hours, cycles, credited, timed = db.execute(
        select(
            func.count(),
            func.sum(StudyPlanCourse.credits),
            func.sum(StudyPlanCourse.hours),
            func.max(StudyPlanCourse.cycle),
            func.count(StudyPlanCourse.credits),
            func.count(StudyPlanCourse.hours),
        ).where(StudyPlanCourse.study_plan_id == plan.id)
    ).one()
    return {
        "id": str(plan.id),
        "version": plan.version,
        "available": count > 0,
        "total_subjects": count,
        "total_credits": str(credits)
        if credited == count and credits is not None
        else None,
        "total_hours": str(hours) if timed == count and hours is not None else None,
        "total_periods": plan.cycle_count or cycles,
        "graduation_language_requirement": plan.graduation_language_requirement,
    }


class AcademicContextService:
    def __init__(self, db):
        self.db = db

    def resolve(
        self, actor, program_id=None, modality_id=None, study_plan_id=None, call_id=None
    ):
        db = self.db
        plans = list(db.scalars(enabled_plans()))
        invalidated: list[str] = []
        requested_plan = next((p for p in plans if p.id == study_plan_id), None)
        if requested_plan and program_id is None:
            program_id = requested_plan.program_id
        if (
            requested_plan
            and requested_plan.program_id == program_id
            and modality_id is None
        ):
            modality_id = requested_plan.delivery_mode_id

        def options(rows):
            return [
                AcademicOption(id=k, name=v)
                for k, v in sorted(rows.items(), key=lambda x: (x[1], str(x[0])))
            ]

        program = choose(
            options({p.program_id: p.program.name for p in plans}),
            program_id,
            "program_id",
            invalidated,
        )
        plans = [p for p in plans if p.program_id == program.selected_id]
        modality = choose(
            options({p.delivery_mode_id: p.mode.name for p in plans if p.mode}),
            modality_id,
            "modality_id",
            invalidated,
        )
        plans = [
            p
            for p in plans
            if p.delivery_mode_id == modality.selected_id and modality.selected_id
        ]
        plan = choose(
            options({p.id: p.version for p in plans}),
            study_plan_id,
            "study_plan_id",
            invalidated,
        )
        selected_plan = next((p for p in plans if p.id == plan.selected_id), None)
        calls = list(db.scalars(available(plan.selected_id))) if selected_plan else []
        call = choose(
            options({c.id: c.name for c in calls}), call_id, "call_id", invalidated
        )
        config = (
            configuration(db, call.selected_id, plan.selected_id)
            if call.selected_id
            else {}
        )
        survey_id = config.get("survey_version_id")
        survey = db.get(TicSurveyVersion, survey_id) if survey_id else None
        completed = bool(
            survey
            and db.scalar(
                select(TicAcademicProfile.id)
                .where(
                    TicAcademicProfile.student_id == actor,
                    TicAcademicProfile.study_plan_id == plan.selected_id,
                    TicAcademicProfile.tic_call_id == call.selected_id,
                    TicAcademicProfile.survey_version_id == survey_id,
                    TicAcademicProfile.status == TicProfileStatus.SUBMITTED,
                )
                .limit(1)
            )
        )
        fields = {
            "program": program,
            "modality": modality,
            "study_plan": plan,
            "call": call,
        }
        reasons = []
        for field, selection in fields.items():
            if not selection.options:
                reasons.append("no_" + field + "_available")

                student_record = None

        curriculum_verification_status = (
            CurriculumVerificationState.UNVERIFIED
        )

        available_itineraries = []

        if selected_plan is not None:
            context_service = CurriculumContextService(db)

            student_record = context_service.student_record(
                actor,
                selected_plan.id,
            )

            detail = context_service.curricula.detail(
                selected_plan.id
            )

            verification = context_service.verification.inspect(
                selected_plan.id,
                curriculum=detail,
            )

            curriculum_verification_status = (
                verification.verification_status
            )

            available_itineraries = (
                detail.available_itineraries
            )
        return AcademicContextRead(
            **fields,
                        verification_status=(
                student_record.verification_status
                if student_record
                else "unverified"
            ),

            curriculum_verification_status=(
                curriculum_verification_status
            ),

            available_itineraries=available_itineraries,

            current_cycle=(
                student_record.current_cycle
                if student_record
                else None
            ),

            academic_record_id=(
                student_record.record_id
                if student_record
                else None
            ),
            curriculum=curriculum(db, selected_plan) if selected_plan else None,
            survey={
                "available": survey is not None,
                "version_id": survey_id,
                "required": config.get("profile_required", False),
                "completed": completed,
            },
            rubric_version_id=config.get("rubric_version_id"),
            rule_version_id=config.get("rule_version_id"),
            required_proposals=config.get("required_proposals"),
            requires_selection=[
                k
                for k, v in fields.items()
                if len(v.options) > 1 and v.selected_id is None
            ],
            invalidated_fields=invalidated,
            can_save_draft=selected_plan is not None,
            can_upload=True,
            can_submit=bool(
                call.selected_id
                and not invalidated
                and (not config.get("profile_required") or completed)
            ),
            blocking_reasons=reasons,
        )


def snapshot(db, cid, plan, stage="summary"):
    config = configuration(db, cid, plan.id)
    if stage == "extended":
        config["rubric_version_id"] = config["extended_rubric_version_id"]
    return {
        "source": "local",
        "stage": stage,
        "verification_status": "unverified",
        "program_id": str(plan.program_id),
        "program_name": plan.program.name,
        "modality_id": str(plan.delivery_mode_id) if plan.delivery_mode_id else None,
        "modality_name": plan.delivery_mode,
        "study_plan_id": str(plan.id),
        "call_id": str(cid),
        "curriculum": curriculum(db, plan),
        **{
            k: str(v) if k.endswith("_id") and v is not None else v
            for k, v in config.items()
        },
    }
