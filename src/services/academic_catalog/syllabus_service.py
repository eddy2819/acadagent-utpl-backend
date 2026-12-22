"""Institutional syllabus registration and retrieval."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    or_,
    select,
)
from sqlalchemy.orm import Session

from src.core.logging import request_id
from src.models.academic_source import AcademicSource
from src.models.audit_event import AuditEvent
from src.models.study_plan import StudyPlan
from src.models.study_plan_course import StudyPlanCourse
from src.models.target_syllabus import TargetSyllabus
from src.schemas.curriculum_syllabus import (
    InstitutionalSyllabusCreate,
    SyllabusDetail,
    SyllabusMatchRequest,
)
from src.schemas.syllabus_extraction import AcademicFact
from src.schemas.target_syllabus import (
    TargetSyllabusCreate,
    TargetSyllabusRead,
)
from src.services.academic_catalog.academic_sources import (
    AcademicSourceService,
)
from src.services.academic_catalog.syllabus_matching import (
    SyllabusMatchingService,
)
from src.services.ai.common import utc_now
from src.services.documents.institutional_syllabus import (
    InstitutionalSyllabusService,
)
from src.services.proposal_validation.common import (
    TicError,
    invalid,
    missing,
)


def authorized_source_exists():
    now = utc_now()

    return (
        select(AcademicSource.id)
        .where(
            AcademicSource.id
            == TargetSyllabus.academic_source_id,

            AcademicSource.document_version_id
            == TargetSyllabus.document_version_id,

            AcademicSource.authorized_at <= now,

            or_(
                AcademicSource.valid_until.is_(None),

                AcademicSource.valid_until > now,
            ),
        )
        .correlate(TargetSyllabus)
        .exists()
    )

def syllabus_in_period(
    reference_date: date,
):
    return (
        TargetSyllabus.valid_from <= reference_date,

        or_(
            TargetSyllabus.valid_until.is_(None),
            TargetSyllabus.valid_until >= reference_date,
        ),
    )


class SyllabusService:
    def __init__(
        self,
        db: Session,
    ):
        self.db = db

        self.matching = SyllabusMatchingService(db)

        self.documents = InstitutionalSyllabusService(db)

    def _course(
        self,
        study_plan_id: UUID,
        course_id: UUID,
        *,
        lock: bool = False,
    ) -> StudyPlanCourse:
        statement = (
            select(StudyPlanCourse)
            .where(
                StudyPlanCourse.id == course_id,

                StudyPlanCourse.study_plan_id
                == study_plan_id,
            )
        )

        if lock:
            statement = statement.with_for_update()

        course = self.db.scalar(statement)

        if course is None:
            raise missing()

        return course

    @staticmethod
    def _group_facts(
        facts: list[AcademicFact],
    ) -> dict[str, list[str]]:
        grouped: dict[str, list[str]] = {}

        for fact in facts:
            values = grouped.setdefault(
                fact.field,
                [],
            )

            if fact.value not in values:
                values.append(fact.value)

        return grouped

    @staticmethod
    def _single(
        values: dict[str, list[str]],
        field: str,
    ) -> str | None:
        items = values.get(field, [])

        if len(items) > 1:
            raise invalid(
                f"Existen valores contradictorios para {field}."
            )

        return items[0] if items else None

    def _number(
        self,
        values: dict[str, list[str]],
        field: str,
    ) -> Decimal | None:
        value = self._single(
            values,
            field,
        )

        if value is None:
            return None

        return Decimal(
            value.replace(",", ".")
        )

    def _validate_course_match(
        self,
        study_plan_id: UUID,
        course_id: UUID,
        values: dict[str, list[str]],
    ) -> None:
        course_code = self._single(
            values,
            "course_code",
        )

        course_name = self._single(
            values,
            "course_name",
        )

        if not course_code and not course_name:
            raise invalid(
                "El documento debe identificar la asignatura."
            )

        result = self.matching.match(
            study_plan_id=study_plan_id,

            data=SyllabusMatchRequest(
                course_code=course_code,
                course_name=course_name,
                credits=self._number(
                    values,
                    "credits",
                ),
                total_hours=self._number(
                    values,
                    "total_hours",
                ),
            ),
        )

        if result.status != "matched":
            raise invalid(
                "La identificación del sílabo es ambigua "
                "o presenta inconsistencias académicas."
            )

        if (
            result.candidates[0].study_plan_course_id
            != course_id
        ):
            raise invalid(
                "El sílabo corresponde a otra asignatura."
            )

    def _validate_dates(
        self,
        values: dict[str, list[str]],
        data: InstitutionalSyllabusCreate,
    ) -> None:
        start = self._single(
            values,
            "valid_from",
        )

        end = self._single(
            values,
            "valid_until",
        )

        if (
            start is not None
            and date.fromisoformat(start) != data.valid_from
        ):
            raise invalid(
                "La fecha inicial difiere del documento."
            )

        if (
            end is not None
            and date.fromisoformat(end) != data.valid_until
        ):
            raise invalid(
                "La fecha final difiere del documento."
            )

    def _hours(
        self,
        values: dict[str, list[str]],
    ) -> dict[str, str] | None:
        components = {}

        for field in (
            "teacher_contact",
            "practical",
            "autonomous",
        ):
            number = self._number(
                values,
                field,
            )

            if number is not None:
                components[field] = number

        total = self._number(
            values,
            "total_hours",
        )

        if total is not None:
            calculated = sum(
                components.values(),
                Decimal("0"),
            )

            if calculated > total:
                raise invalid(
                    "Las horas por componente superan "
                    "el total declarado."
                )

            if len(components) == 3 and calculated != total:
                raise invalid(
                    "La distribución de horas es inconsistente."
                )

        if not components:
            return None

        return {
            key: str(value)
            for key, value in components.items()
        }

    def _ensure_available_period(
        self,
        course_id: UUID,
        data: InstitutionalSyllabusCreate,
    ) -> None:
        duplicate = self.db.scalar(
            select(TargetSyllabus.id)
            .where(
                TargetSyllabus.study_plan_course_id
                == course_id,

                TargetSyllabus.document_version_id
                == data.document_version_id,
            )
            .limit(1)
        )

        if duplicate is not None:
            raise TicError(
                "syllabus_duplicate",
                "Esta versión documental ya está registrada "
                "para la asignatura.",
            )

        conditions = [
            TargetSyllabus.study_plan_course_id
            == course_id,

            or_(
                TargetSyllabus.valid_until.is_(None),
                TargetSyllabus.valid_until >= data.valid_from,
            ),
        ]

        if data.valid_until is not None:
            conditions.append(
                TargetSyllabus.valid_from <= data.valid_until
            )

        overlap = self.db.scalar(
            select(TargetSyllabus.id)
            .where(*conditions)
            .limit(1)
        )

        if overlap is not None:
            raise TicError(
                "syllabus_period_overlap",
                "Existe otro sílabo con un período "
                "de vigencia superpuesto.",
            )

    def register(
        self,
        *,
        actor_id: UUID,
        study_plan_id: UUID,
        course_id: UUID,
        data: InstitutionalSyllabusCreate,
    ) -> TargetSyllabusRead:
        self._course(
            study_plan_id,
            course_id,
        )

        facts = self.documents.verify(
            data
        )

        values = self._group_facts(
            facts
        )

        if not values.get("minimum_contents"):
            raise invalid(
                "El sílabo debe contener contenidos mínimos."
            )

        self._course(
            study_plan_id,
            course_id,
            lock=True,
        )

        AcademicSourceService(
            self.db
        ).require_valid(
            data.academic_source_id
        )

        self._validate_course_match(
            study_plan_id,
            course_id,
            values,
        )

        self._validate_dates(
            values,
            data,
        )

        self._ensure_available_period(
            course_id,
            data,
        )

        record = TargetSyllabusCreate(
            study_plan_course_id=course_id,
            document_version_id=data.document_version_id,

            minimum_contents=values["minimum_contents"],

            learning_outcomes=values.get(
                "learning_outcomes"
            ),

            competencies=values.get(
                "competencies"
            ),

            hours_by_component=self._hours(
                values
            ),

            valid_from=data.valid_from,
            valid_until=data.valid_until,
        )

        syllabus = TargetSyllabus(
            **record.model_dump(),
            academic_source_id=data.academic_source_id,
        )

        self.db.add(syllabus)

        self.db.flush()

        self.db.add(
            AuditEvent(
                actor_id=actor_id,
                action="target_syllabus.registered",
                entity_type="target_syllabi",
                entity_id=syllabus.id,
                request_id=request_id.get(),
                details={
                    "study_plan_id": str(study_plan_id),
                    "study_plan_course_id": str(course_id),
                    "academic_source_id": str(
                        data.academic_source_id
                    ),
                    "document_version_id": str(
                        data.document_version_id
                    ),
                    "document_sha256": data.document_sha256,
                    "evidence_count": len(facts),
                    "evidence_pages": sorted(
                        {fact.page for fact in facts}
                    ),
                    "human_reviewed": True,
                },
            )
        )

        return TargetSyllabusRead.model_validate(
            syllabus
        )

    def current(
        self,
        *,
        study_plan_id: UUID,
        course_id: UUID,
        reference_date: date,
    ) -> SyllabusDetail:
        course = self._course(
            study_plan_id,
            course_id,
        )

        plan = self.db.get(
            StudyPlan,
            study_plan_id,
        )

        statement = (
            select(TargetSyllabus)
            .where(
                TargetSyllabus.study_plan_course_id
                == course_id,

                *syllabus_in_period(reference_date),

                authorized_source_exists(),
            )
            .order_by(
                TargetSyllabus.valid_from.desc()
            )
            .limit(2)
        )

        records = list(
            self.db.scalars(statement)
        )

        if not records:
            raise TicError(
                "syllabus_not_found",
                "La asignatura no tiene un sílabo "
                "disponible para la fecha consultada.",
                404,
            )

        if len(records) > 1:
            raise TicError(
                "syllabus_ambiguous",
                "Existen varios sílabos vigentes "
                "para la misma asignatura.",
            )

        assert plan is not None

        return SyllabusDetail(
            study_plan_id=plan.id,
            study_plan_version=plan.version,
            study_plan_active=plan.is_active,
            study_plan_course_id=course.id,
            course_code=course.code,
            course_name=course.name,
            cycle=course.cycle,
            syllabus=TargetSyllabusRead.model_validate(
                records[0]
            ),
        )

    def history(
        self,
        *,
        study_plan_id: UUID,
        course_id: UUID,
        offset: int,
        limit: int,
    ) -> list[TargetSyllabusRead]:
        self._course(
            study_plan_id,
            course_id,
        )

        statement = (
            select(TargetSyllabus)
            .where(
                TargetSyllabus.study_plan_course_id
                == course_id
            )
            .order_by(
                TargetSyllabus.valid_from.desc(),
                TargetSyllabus.id,
            )
            .offset(offset)
            .limit(limit)
        )

        return [
            TargetSyllabusRead.model_validate(row)
            for row in self.db.scalars(statement)
        ]

    def close_period(
        self,
        *,
        actor_id: UUID,
        study_plan_id: UUID,
        course_id: UUID,
        syllabus_id: UUID,
        valid_until: date,
    ) -> TargetSyllabusRead:
        self._course(
            study_plan_id,
            course_id,
            lock=True,
        )

        syllabus = self.db.scalar(
            select(TargetSyllabus)
            .where(
                TargetSyllabus.id == syllabus_id,
                TargetSyllabus.study_plan_course_id
                == course_id,
            )
            .with_for_update()
        )

        if syllabus is None:
            raise missing()

        if syllabus.valid_until is not None:
            raise TicError(
                "syllabus_already_closed",
                "El período del sílabo ya está cerrado.",
            )

        if valid_until < syllabus.valid_from:
            raise invalid(
                "La fecha final es anterior al inicio de vigencia."
            )

        syllabus.valid_until = valid_until

        self.db.add(
            AuditEvent(
                actor_id=actor_id,
                action="target_syllabus.period_closed",
                entity_type="target_syllabi",
                entity_id=syllabus.id,
                request_id=request_id.get(),
                details={
                    "valid_until": valid_until.isoformat(),
                },
            )
        )

        self.db.flush()

        return TargetSyllabusRead.model_validate(
            syllabus
        )
