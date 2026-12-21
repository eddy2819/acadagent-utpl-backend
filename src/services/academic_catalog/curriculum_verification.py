from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.enums import (
    CurriculumReviewStatus,
    CurriculumVerificationState,
)
from src.models import StudyPlan
from src.models.academic_source import AcademicSource
from src.models.curriculum_review import CurriculumReview

from src.schemas.curriculum import CurriculumDetailRead
from src.schemas.curriculum_verification import (
    CurriculumReviewCreate,
    CurriculumReviewHistoryRead,
    CurriculumReviewRead,
    CurriculumVerificationRead,
)
from src.services.academic_catalog.academic_sources import (
    AcademicSourceService,
)
from src.services.academic_catalog.curriculum import (
    CurriculumService,
)
from src.services.academic_catalog.curriculum_traceability import (
    calculate_curriculum_hash,
)
from src.services.proposal_validation.common import (
    TicError,
    audit,
    invalid,
    missing,
)


class CurriculumVerificationService:
    def __init__(self, db: Session):
        self.db = db

        self.curricula = CurriculumService(db)
        self.sources = AcademicSourceService(db)

    def latest_review(
        self,
        plan_id: UUID,
    ) -> CurriculumReview | None:
        statement = (
            select(CurriculumReview)
            .where(
                CurriculumReview.study_plan_id == plan_id
            )
            .order_by(
                CurriculumReview.revision_number.desc()
            )
            .limit(1)
        )

        return self.db.scalar(statement)

    def inspect(
        self,
        plan_id: UUID,
        *,
        curriculum: CurriculumDetailRead | None = None,
    ) -> CurriculumVerificationRead:
        detail = curriculum or self.curricula.detail(plan_id)

        if (
            detail.plan.id != plan_id
            or detail.selected_cycle is not None
            or detail.selected_itinerary is not None
        ):
            raise invalid(
                "La verificación requiere la malla completa."
            )

        current_hash = calculate_curriculum_hash(detail)

        review = self.latest_review(plan_id)

        if review is None:
            return CurriculumVerificationRead(
                study_plan_id=plan_id,
                version=detail.plan.version,
                verification_status=(
                    CurriculumVerificationState.UNVERIFIED
                ),
                available_for_reference=False,
                content_sha256=current_hash,
                limitations=[
                    "curriculum_not_reviewed"
                ],
            )

        state = CurriculumVerificationState(
            review.status
        )

        limitations = []

        source = None

        if review.academic_source_id:
            source = self.db.get(
                AcademicSource,
                review.academic_source_id,
            )

        now = datetime.now(UTC)

        if review.status == CurriculumReviewStatus.REJECTED:
            limitations.append(
                "curriculum_rejected"
            )

        elif review.content_sha256 != current_hash:
            state = CurriculumVerificationState.OUTDATED

            limitations.append(
                "curriculum_changed_after_review"
            )

        elif review.academic_source_id and (
            source is None
            or source.authorized_at > now
            or (
                source.valid_until is not None
                and source.valid_until <= now
            )
        ):
            state = (
                CurriculumVerificationState.SOURCE_EXPIRED
            )

            limitations.append(
                "academic_source_unavailable"
            )

        elif state == CurriculumVerificationState.REFERENCE:
            limitations.append(
                "reference_only"
            )

        available = (
            review.available_for_reference
            and state in {
                CurriculumVerificationState.REFERENCE,
                CurriculumVerificationState.VERIFIED,
            }
        )

        return CurriculumVerificationRead(
            study_plan_id=plan_id,
            version=detail.plan.version,
            verification_status=state,
            available_for_reference=available,
            content_sha256=current_hash,
            review_id=review.id,
            revision_number=review.revision_number,
            academic_source_id=review.academic_source_id,
            reviewed_at=review.reviewed_at,
            source_valid_until=(
                source.valid_until if source else None
            ),
            limitations=limitations,
        )

    def create_review(
        self,
        plan_id: UUID,
        actor_id: UUID,
        data: CurriculumReviewCreate,
    ) -> CurriculumReviewRead:
        plan = self.db.scalar(
            select(StudyPlan)
            .where(StudyPlan.id == plan_id)
            .with_for_update()
        )

        if plan is None:
            raise missing()

        detail = self.curricula.detail(plan_id)

        if detail.totals.total_courses == 0:
            raise invalid(
                "La malla no contiene asignaturas."
            )

        current_hash = calculate_curriculum_hash(detail)

        if current_hash != data.expected_content_sha256:
            raise TicError(
                "curriculum_changed",
                "La malla cambió durante la revisión. "
                "Consulta nuevamente su contenido.",
            )

        if data.academic_source_id:
            self.sources.require_valid(
                data.academic_source_id
            )

        if data.status == CurriculumReviewStatus.VERIFIED:
            self._validate_completeness(detail)

        previous = self.latest_review(plan_id)

        revision = (
            previous.revision_number + 1
            if previous
            else 1
        )

        review = CurriculumReview(
            study_plan_id=plan.id,
            academic_source_id=data.academic_source_id,
            status=data.status.value,
            available_for_reference=(
                data.available_for_reference
            ),
            content_sha256=current_hash,
            curriculum_snapshot=detail.model_dump(
                mode="json"
            ),
            reviewed_by=actor_id,
            reviewed_at=datetime.now(UTC),
            observations=data.observations,
            revision_number=revision,
        )

        self.db.add(review)
        self.db.flush()

        audit(
            self.db,
            actor_id,
            review,
            "curriculum.review.created",
        )

        return CurriculumReviewRead.model_validate(
            review
        )

    def history(
        self,
        plan_id: UUID,
        *,
        offset: int = 0,
        limit: int = 20,
    ) -> CurriculumReviewHistoryRead:
        self.curricula.get_plan(plan_id)

        statement = select(CurriculumReview).where(
            CurriculumReview.study_plan_id == plan_id
        )

        total = self.db.scalar(
            select(func.count()).select_from(
                statement.subquery()
            )
        ) or 0

        rows = self.db.scalars(
            statement
            .order_by(
                CurriculumReview.revision_number.desc()
            )
            .offset(offset)
            .limit(limit)
        ).all()

        return CurriculumReviewHistoryRead(
            study_plan_id=plan_id,
            total=total,
            offset=offset,
            limit=limit,
            items=[
                CurriculumReviewRead.model_validate(row)
                for row in rows
            ],
        )

    def get_revision_snapshot(
        self,
        plan_id: UUID,
        revision_number: int,
    ) -> CurriculumDetailRead:
        review = self.db.scalar(
            select(CurriculumReview).where(
                CurriculumReview.study_plan_id == plan_id,
                CurriculumReview.revision_number
                == revision_number,
            )
        )

        if review is None:
            raise missing()

        detail = CurriculumDetailRead.model_validate(
            review.curriculum_snapshot
        )

        if (
            calculate_curriculum_hash(detail)
            != review.content_sha256
        ):
            raise TicError(
                "curriculum_integrity_error",
                "El contenido de la revisión "
                "no coincide con su huella registrada.",
            )

        return detail

    @staticmethod
    def _validate_completeness(
        detail: CurriculumDetailRead,
    ) -> None:
        if not detail.plan.cycle_count:
            raise invalid(
                "La malla requiere una cantidad de ciclos."
            )

        if detail.totals.total_credits is None:
            raise invalid(
                "Existen asignaturas sin créditos."
            )

        if detail.totals.total_hours is None:
            raise invalid(
                "Existen asignaturas sin horas."
            )

        expected_cycles = set(
            range(1, detail.plan.cycle_count + 1)
        )

        existing_cycles = {
            cycle.cycle
            for cycle in detail.cycles
        }

        if expected_cycles != existing_cycles:
            raise invalid(
                "La distribución de ciclos está incompleta."
            )

        for cycle in detail.cycles:
            for course in cycle.courses:
                if not course.curricular_group:
                    raise invalid(
                        f"La asignatura {course.code} "
                        "no tiene grupo curricular."
                    )

                if course.options:
                    available = {
                        option.itinerary
                        for option in course.options
                    }

                    if available != set(
                        detail.available_itineraries
                    ):
                        raise invalid(
                            f"La asignatura {course.code} "
                            "tiene itinerarios incompletos."
                        )
