"""Institutional syllabus review and publication workflow."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.study_plan_course import StudyPlanCourse
from src.models.syllabus_draft import SyllabusDraft
from src.models.syllabus_revision import SyllabusRevision
from src.schemas.curriculum_syllabus import (
    InstitutionalSyllabusCreate,
)
from src.schemas.syllabus_extraction import AcademicFact
from src.schemas.syllabus_workflow import (
    SyllabusDraftApproval,
    SyllabusDraftCorrection,
    SyllabusDraftCreate,
    SyllabusDraftRead,
    SyllabusDraftRejection,
    SyllabusRevisionRead,
)
from src.services.academic_catalog.academic_sources import (
    AcademicSourceService,
)
from src.services.academic_catalog.syllabus_service import (
    SyllabusService,
)
from src.services.ai.common import utc_now
from src.services.documents.institutional_extraction import (
    InstitutionalExtractionResult,
)
from src.services.proposal_validation.common import (
    TicError,
    audit,
    invalid,
    missing,
)


class SyllabusWorkflowService:
    EDITABLE_STATES = frozenset(
        {
            "pending_review",
            "corrected",
        }
    )

    def __init__(
        self,
        db: Session,
    ):
        self.db = db

    def get(
        self,
        draft_id: UUID,
        *,
        lock: bool = False,
    ) -> SyllabusDraft:
        statement = select(
            SyllabusDraft
        ).where(
            SyllabusDraft.id == draft_id
        )

        if lock:
            statement = statement.with_for_update()

        draft = self.db.scalar(statement)

        if draft is None:
            raise missing()

        return draft

    @staticmethod
    def _ensure_editable(
        draft: SyllabusDraft,
        expected_revision: int,
    ) -> None:
        if draft.status not in (
            SyllabusWorkflowService.EDITABLE_STATES
        ):
            raise TicError(
                "syllabus_draft_closed",
                "El borrador ya fue resuelto.",
            )

        if draft.revision != expected_revision:
            raise TicError(
                "syllabus_revision_conflict",
                "El borrador fue modificado por otro usuario.",
            )

    def _record_revision(
        self,
        *,
        draft: SyllabusDraft,
        actor_id: UUID,
        action: str,
        observation: str | None = None,
    ) -> None:
        revision = SyllabusRevision(
            draft_id=draft.id,
            revision=draft.revision,
            action=action,
            facts=draft.facts,
            observation=observation,
            actor_id=actor_id,
        )

        self.db.add(revision)

        audit(
            self.db,
            actor_id,
            draft,
            f"syllabus_draft.{action}",
        )

        self.db.flush()

    def create(
        self,
        *,
        actor_id: UUID,
        data: SyllabusDraftCreate,
        extraction: InstitutionalExtractionResult,
    ) -> SyllabusDraftRead:
        course = self.db.scalar(
            select(StudyPlanCourse)
            .where(
                StudyPlanCourse.id
                == data.study_plan_course_id,

                StudyPlanCourse.study_plan_id
                == data.study_plan_id,
            )
        )

        if course is None:
            raise missing()

        source = AcademicSourceService(
            self.db
        ).require_valid(
            data.academic_source_id
        )

        if (
            source.document_version_id
            != extraction.document_version_id
        ):
            raise invalid(
                "La extracción corresponde a otra fuente."
            )

        if len(extraction.facts) > 2000:
            raise invalid(
                "La extracción excede el límite de evidencias."
            )

        draft = SyllabusDraft(
            study_plan_course_id=course.id,
            academic_source_id=source.id,
            document_version_id=extraction.document_version_id,
            document_sha256=extraction.document_sha256,
            status="pending_review",
            revision=1,
            facts=[
                fact.model_dump(
                    mode="json"
                )
                for fact in extraction.facts
            ],
            extraction_metadata=extraction.metadata,
            created_by=actor_id,
        )

        self.db.add(draft)

        self.db.flush()

        self._record_revision(
            draft=draft,
            actor_id=actor_id,
            action="extracted",
        )

        return SyllabusDraftRead.model_validate(
            draft
        )

    def correct(
        self,
        *,
        actor_id: UUID,
        draft_id: UUID,
        data: SyllabusDraftCorrection,
    ) -> SyllabusDraftRead:
        draft = self.get(
            draft_id,
            lock=True,
        )

        self._ensure_editable(
            draft,
            data.expected_revision,
        )

        draft.facts = [
            fact.model_dump(
                mode="json"
            )
            for fact in data.facts
        ]

        draft.revision += 1

        draft.status = "corrected"

        self._record_revision(
            draft=draft,
            actor_id=actor_id,
            action="corrected",
            observation=data.observation,
        )

        return SyllabusDraftRead.model_validate(
            draft
        )

    def approve(
        self,
        *,
        actor_id: UUID,
        draft_id: UUID,
        data: SyllabusDraftApproval,
    ) -> SyllabusDraftRead:
        draft = self.get(
            draft_id,
            lock=True,
        )

        self._ensure_editable(
            draft,
            data.expected_revision,
        )

        if not draft.facts:
            raise invalid(
                "El borrador no contiene evidencias."
            )

        if draft.extraction_metadata.get(
            "requires_ocr"
        ):
            raise invalid(
                "El documento contiene páginas sin texto. "
                "Se requiere una versión documental completa."
            )

        course = self.db.get(
            StudyPlanCourse,
            draft.study_plan_course_id,
        )

        if course is None:
            raise missing()

        registration = InstitutionalSyllabusCreate(
            academic_source_id=draft.academic_source_id,
            document_version_id=draft.document_version_id,
            document_sha256=draft.document_sha256,

            valid_from=data.valid_from,
            valid_until=data.valid_until,

            reviewed=True,

            facts=[
                AcademicFact.model_validate(item)
                for item in draft.facts
            ],
        )

        published = SyllabusService(
            self.db
        ).register(
            actor_id=actor_id,
            study_plan_id=course.study_plan_id,
            course_id=course.id,
            data=registration,
        )

        draft.status = "approved"

        draft.revision += 1

        draft.reviewed_by = actor_id

        draft.reviewed_at = utc_now()

        draft.target_syllabus_id = published.id

        self._record_revision(
            draft=draft,
            actor_id=actor_id,
            action="approved",
            observation=data.observation,
        )

        return SyllabusDraftRead.model_validate(
            draft
        )

    def reject(
        self,
        *,
        actor_id: UUID,
        draft_id: UUID,
        data: SyllabusDraftRejection,
    ) -> SyllabusDraftRead:
        draft = self.get(
            draft_id,
            lock=True,
        )

        self._ensure_editable(
            draft,
            data.expected_revision,
        )

        draft.status = "rejected"

        draft.revision += 1

        draft.reviewed_by = actor_id

        draft.reviewed_at = utc_now()

        self._record_revision(
            draft=draft,
            actor_id=actor_id,
            action="rejected",
            observation=data.observation,
        )

        return SyllabusDraftRead.model_validate(
            draft
        )

    def history(
        self,
        draft_id: UUID,
        *,
        offset: int = 0,
        limit: int = 20,
    ) -> list[SyllabusRevisionRead]:
        self.get(draft_id)

        statement = (
            select(SyllabusRevision)
            .where(
                SyllabusRevision.draft_id == draft_id
            )
            .order_by(
                SyllabusRevision.revision.desc()
            )
            .offset(offset)
            .limit(limit)
        )

        return [
            SyllabusRevisionRead.model_validate(row)
            for row in self.db.scalars(statement)
        ]
