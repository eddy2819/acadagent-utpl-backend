from uuid import UUID

from sqlalchemy.orm import Session

from src.enums import CurriculumVerificationState
from src.schemas.curriculum_context import (
    CurriculumContextItem,
)
from src.services.proposal_validation.curriculum_context import (
    CurriculumContextService,
)


def serialize_curriculum(
    item: CurriculumContextItem,
) -> dict:
    curriculum = item.curriculum

    verification = item.verification

    courses = []

    for cycle in curriculum.cycles:
        for course in cycle.courses:
            courses.append(
                {
                    "course_id": str(course.id),
                    "code": course.code,
                    "name": course.name,
                    "cycle": course.cycle,
                                        "syllabus_available": (
                        str(course.id)
                        in item.syllabi
                    ),

                    "syllabus": item.syllabi.get(
                        str(course.id)
                    ),

                    "credits": (
                        str(course.credits)
                        if course.credits is not None
                        else None
                    ),

                    "hours": (
                        str(course.hours)
                        if course.hours is not None
                        else None
                    ),

                    "curricular_group": (
                        course.curricular_group
                    ),

                    "curricular_unit": (
                        course.curricular_unit
                    ),

                    "prerequisites": [
                        prerequisite.model_dump(
                            mode="json"
                        )
                        for prerequisite in course.prerequisites
                    ],

                    "itinerary_options": [
                        option.model_dump(
                            mode="json"
                        )
                        for option in course.options
                    ],
                }
            )

    return {
        "usage": item.usage.value,

        "study_plan_id": str(curriculum.plan.id),

        "version": curriculum.plan.version,

        "program": curriculum.plan.program_name,

        "modality": curriculum.plan.delivery_mode,

        "selected_itinerary": (
            curriculum.selected_itinerary
        ),

        "verification_status": (
            verification.verification_status.value
        ),

        "institutionally_verified": (
            verification.verification_status
            == CurriculumVerificationState.VERIFIED
        ),

        "content_sha256": verification.content_sha256,

        "review_id": (
            str(verification.review_id)
            if verification.review_id
            else None
        ),

        "academic_source_id": (
            str(verification.academic_source_id)
            if verification.academic_source_id
            else None
        ),

        "syllabus_coverage": {
            "total_courses": len(courses),

            "available_syllabi": sum(
                1
                for course in courses
                if course["syllabus_available"]
            ),

            "missing_syllabi": sum(
                1
                for course in courses
                if not course["syllabus_available"]
            ),
        },

        "courses": courses,
    }


class AgentCurriculumService:
    """Acceso interno al contexto congelado de una ejecución."""

    def __init__(self, db: Session):
        self.context_service = CurriculumContextService(db)

    def load(
        self,
        submission_id: UUID,
    ) -> dict:
        context = self.context_service.for_agent(
            submission_id
        )

        primary = context.primary_curriculum

        state = primary.verification.verification_status

        primary_usable = state not in {
            CurriculumVerificationState.REJECTED,
            CurriculumVerificationState.OUTDATED,
            CurriculumVerificationState.SOURCE_EXPIRED,
        }

        return {
            "schema_version": context.schema_version,

            "captured_at": (
                context.captured_at.isoformat()
            ),

            "student_verification_status": str(
                context.student_verification_status
            ),

            "selected_itinerary": (
                context.selected_itinerary
            ),

            "itinerary_source": context.itinerary_source,

            "primary_curriculum": (
                serialize_curriculum(primary)
                if primary_usable
                else None
            ),

            "reference_curricula": [
                serialize_curriculum(reference)
                for reference in context.reference_curricula

                if reference.verification.available_for_reference
            ],

            "limitations": context.limitations,

            "evaluation_policy": {
                "primary_curriculum_available": (
                    primary_usable
                ),

                "allow_institutional_conclusions": (
                    state
                    == CurriculumVerificationState.VERIFIED
                ),

                "reference_is_supplementary": True,

                "allow_reference_as_student_training": False,

                "allow_automatic_course_equivalence": False,

                "allow_assumed_student_competencies": False,

                "allow_assumed_completed_courses": False,

                "allow_combined_itineraries": False,

                "require_human_review": True,

                                "require_syllabus_evidence": True,

                "allow_invented_syllabus_contents": False,

                "allow_missing_syllabus_as_negative_evidence": False,

                "allow_syllabus_as_proof_of_course_completion": False,

                "allow_reference_syllabus_as_student_training": False,
            },
        }
