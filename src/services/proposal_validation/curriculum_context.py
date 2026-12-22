from datetime import UTC, datetime,date
from uuid import UUID
from zoneinfo import ZoneInfo
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.enums import (
    AcademicRecordStatus,
    CurriculumUsage,
    CurriculumVerificationState,
)
from src.models import (
    StudyPlan,
    Submission,
    TicContext,
)
from src.models.student_academic_record import (
    StudentAcademicRecord,
)
from src.schemas.curriculum_context import (
    AgentCurriculumContextRead,
    CurriculumContextItem,
    StudentCurriculumContextRead,
    StudentCurriculumRecordRead,
    SubmissionCurriculumContextRead,
)
from src.services.academic_catalog.curriculum import (
    CurriculumError,
    CurriculumService,
)
from src.services.academic_catalog.curriculum_verification import (
    CurriculumVerificationService,
)
from src.services.academic_catalog.registry import (
    enabled_plans,
)
from src.services.proposal_validation.common import (
    TicError,
    invalid,
    missing,
)
from src.services.submissions.service import (
    get_submission,
)
from src.services.academic_catalog.syllabus_context import (
    SyllabusContextService,
)


class CurriculumContextService:
    def __init__(self, db: Session):
        self.db = db

        self.curricula = CurriculumService(db)
        self.syllabi = SyllabusContextService(db)

        self.verification = (
            CurriculumVerificationService(db)
        )

    def student_record(
        self,
        student_id: UUID,
        plan_id: UUID,
    ) -> StudentCurriculumRecordRead:
        statement = select(
            StudentAcademicRecord
        ).where(
            StudentAcademicRecord.student_id == student_id,
            StudentAcademicRecord.study_plan_id == plan_id,
            StudentAcademicRecord.status
            == AcademicRecordStatus.ACTIVE,
        )

        record = self.db.scalar(statement)

        if record is None:
            return StudentCurriculumRecordRead(
                study_plan_id=plan_id,
                verification_status="unverified",
            )

        return StudentCurriculumRecordRead(
            record_id=record.id,
            study_plan_id=record.study_plan_id,
            current_cycle=record.current_cycle,
            admission_period_id=record.admission_period_id,
            verification_status=record.verification_status,
            verified_at=record.verified_at,
            is_primary=record.is_primary,
        )

    def resolve_student_plan(
        self,
        student_id: UUID,
        requested_plan_id: UUID | None = None,
    ) -> StudyPlan:
        if requested_plan_id is not None:
            plan = self.db.scalar(
                enabled_plans().where(
                    StudyPlan.id == requested_plan_id
                )
            )

            if plan is None:
                raise invalid(
                    "La malla seleccionada no está habilitada."
                )

            return plan

        statement = (
            enabled_plans()
            .join(
                StudentAcademicRecord,
                StudentAcademicRecord.study_plan_id
                == StudyPlan.id,
            )
            .where(
                StudentAcademicRecord.student_id
                == student_id,

                StudentAcademicRecord.status
                == AcademicRecordStatus.ACTIVE,

                StudentAcademicRecord.is_primary.is_(True),
            )
        )

        plan = self.db.scalar(statement)

        if plan is None:
            raise invalid(
                "Selecciona una malla o registra "
                "tu trayectoria académica principal."
            )

        return plan

    def student_context(
        self,
        student_id: UUID,
        *,
        plan_id: UUID | None = None,
        itinerary: int | None = None,
    ) -> StudentCurriculumContextRead:
        plan = self.resolve_student_plan(
            student_id,
            plan_id,
        )

        record = self.student_record(
            student_id,
            plan.id,
        )

        try:
            full_curriculum = self.curricula.detail(
                plan.id
            )

            selected_curriculum = (
                self.curricula.detail(
                    plan.id,
                    itinerary=itinerary,
                )
                if itinerary is not None
                else full_curriculum
            )

        except CurriculumError as error:
            raise invalid(str(error)) from error

        verification = self.verification.inspect(
            plan.id,
            curriculum=full_curriculum,
        )

        limitations = list(
            verification.limitations
        )

        if record.verification_status != "verified":
            limitations.append(
                "student_record_not_verified"
            )

        if (
            full_curriculum.available_itineraries
            and itinerary is None
        ):
            limitations.append(
                "student_itinerary_not_selected"
            )

        if itinerary is not None:
            limitations.append(
                "student_itinerary_self_declared"
            )

        if selected_curriculum.totals.total_courses == 0:
            limitations.append(
                "curriculum_without_courses"
            )

        if any(
            course.curricular_group is None
            for cycle in selected_curriculum.cycles
            for course in cycle.courses
        ):
            limitations.append(
                "incomplete_curricular_groups"
            )

        return StudentCurriculumContextRead(
            study_plan_id=plan.id,
            student_record=record,

            primary_curriculum=CurriculumContextItem(
                usage=CurriculumUsage.PRIMARY,
                verification=verification,
                curriculum=selected_curriculum,
            ),

            selected_itinerary=itinerary,

            itinerary_source=(
                "student_declared"
                if itinerary is not None
                else "not_selected"
            ),

            limitations=sorted(set(limitations)),
        )

    def reference_curricula(
        self,
        primary_plan_id: UUID,
    ) -> list[CurriculumContextItem]:
        primary = self.curricula.get_plan(
            primary_plan_id
        )

        if primary.delivery_mode_id is None:
            return []

        statement = (
            select(StudyPlan)
            .where(
                StudyPlan.id != primary.id,

                StudyPlan.program_id
                == primary.program_id,

                StudyPlan.delivery_mode_id
                == primary.delivery_mode_id,
            )
            .order_by(
                StudyPlan.version,
                StudyPlan.id,
            )
        )

        candidates = self.db.scalars(
            statement
        ).all()

        references = []

        for candidate in candidates:
            review = self.verification.latest_review(
                candidate.id
            )

            if not review or not review.available_for_reference:
                continue

            try:
                detail = self.curricula.detail(
                    candidate.id
                )

            except CurriculumError:
                continue

            verification = self.verification.inspect(
                candidate.id,
                curriculum=detail,
            )

            if not verification.available_for_reference:
                continue

            if detail.totals.total_courses == 0:
                continue

            references.append(
                CurriculumContextItem(
                    usage=CurriculumUsage.REFERENCE,
                    verification=verification,
                    curriculum=detail,
                )
            )

        return references

    def build_agent_context(
        self,
        student_id: UUID,
        plan_id: UUID,
        *,
        itinerary: int | None = None,
        captured_at: datetime | None = None,
    ) -> AgentCurriculumContextRead:
        student = self.student_context(
            student_id,
            plan_id=plan_id,
            itinerary=itinerary,
        )

        references = self.reference_curricula(
            student.study_plan_id
        )

        limitations = list(student.limitations)

        capture_time = (
            captured_at or datetime.now(UTC)
        )

        reference_date = capture_time.astimezone(
            ZoneInfo("America/Guayaquil")
        ).date()

        primary = self._attach_syllabi(
            student.primary_curriculum,
            reference_date,
        )

        references = [
            self._attach_syllabi(
                reference,
                reference_date,
            )
            for reference in references
        ]

        total_primary_courses = sum(
            len(cycle.courses)
            for cycle in primary.curriculum.cycles
        )

        if len(primary.syllabi) < total_primary_courses:
            limitations.append(
                "incomplete_primary_syllabus_coverage"
            )

        if any(
            len(reference.syllabi)
            < sum(
                len(cycle.courses)
                for cycle in reference.curriculum.cycles
            )
            for reference in references
        ):
            limitations.append(
                "incomplete_reference_syllabus_coverage"
            )

        if not references:
            limitations.append(
                "no_authorized_reference_curricula"
            )

        if any(
            item.verification.verification_status
            == CurriculumVerificationState.REFERENCE

            for item in references
        ):
            limitations.append(
                "supplementary_unverified_reference"
            )

        return AgentCurriculumContextRead(
            schema_version=2,

            captured_at=capture_time,

            primary_curriculum=primary,

            reference_curricula=references,

            selected_itinerary=student.selected_itinerary,

            itinerary_source=student.itinerary_source,

            student_verification_status=(
                student.student_record.verification_status
            ),

            limitations=sorted(set(limitations)),
        )

    def submission_context(
        self,
        student_id: UUID,
        submission_id: UUID,
    ) -> SubmissionCurriculumContextRead:
        submission = get_submission(
            self.db,
            student_id,
            submission_id,
        )

        if submission.submitted_at is None:
            raise TicError(
                "submission_not_submitted",
                "La entrega todavía no ha sido presentada.",
            )

        context = self._read_snapshot(
            submission.id
        )

        return SubmissionCurriculumContextRead(
            submission_id=submission.id,
            submitted_at=submission.submitted_at,
            context=context,
        )

    def for_agent(
        self,
        submission_id: UUID,
    ) -> AgentCurriculumContextRead:
        """Uso interno del flujo de evaluación autorizado."""

        submission = self.db.get(
            Submission,
            submission_id,
        )

        if submission is None:
            raise missing()

        if submission.submitted_at is None:
            raise TicError(
                "submission_not_submitted",
                "La evaluación requiere una entrega presentada.",
            )

        return self._read_snapshot(
            submission_id
        )

    def _read_snapshot(
        self,
        submission_id: UUID,
    ) -> AgentCurriculumContextRead:
        context = self.db.get(
            TicContext,
            submission_id,
        )

        if context is None:
            raise missing()

        snapshot = context.academic_snapshot or {}

        frozen_context = snapshot.get(
            "curriculum_context"
        )

        if frozen_context is None:
            raise TicError(
                "curriculum_snapshot_unavailable",
                "La entrega no contiene un contexto "
                "curricular histórico registrado.",
            )

        result = AgentCurriculumContextRead.model_validate(
            frozen_context
        )

        if (
            result.primary_curriculum.curriculum.plan.id
            != context.study_plan_id
        ):
            raise TicError(
                "curriculum_snapshot_mismatch",
                "La malla histórica no corresponde "
                "a la entrega.",
            )

        return result

    def _attach_syllabi(
        self,
        item: CurriculumContextItem,
        reference_date: date,
    ) -> CurriculumContextItem:
        curriculum = item.curriculum

        course_ids = [
            course.id
            for cycle in curriculum.cycles
            for course in cycle.courses
        ]

        syllabi = self.syllabi.for_courses(
            study_plan_id=curriculum.plan.id,
            course_ids=course_ids,
            reference_date=reference_date,
        )

        return item.model_copy(
            update={
                "syllabi": syllabi
            }
        )
