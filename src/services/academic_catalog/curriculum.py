from collections import defaultdict
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.models import AcademicProgram, StudyPlan
from src.models.curriculum import (
    curriculum_view,
    itinerary_view,
)
from src.schemas.curriculum import (
    CurriculumCourseRead,
    CurriculumCycleRead,
    CurriculumDetailRead,
    CurriculumListRead,
    CurriculumOptionRead,
    CurriculumPlanRead,
    CurriculumPrerequisiteRead,
    CurriculumSummaryRead,
    CurriculumTotalsRead,
)
from src.services.academic_catalog.service import (
    get_study_plan,
)


class CurriculumError(ValueError):
    """Invalid curriculum selection or inconsistent data."""


def complete_sum(
    values: list[Decimal | None],
) -> Decimal | None:
    if any(value is None for value in values):
        return None

    return sum(
        (value for value in values if value is not None),
        Decimal("0"),
    )


def calculate_totals(
    courses: list[CurriculumCourseRead],
) -> CurriculumTotalsRead:
    return CurriculumTotalsRead(
        total_courses=len(courses),
        total_credits=complete_sum(
            [course.credits for course in courses]
        ),
        total_hours=complete_sum(
            [course.hours for course in courses]
        ),
    )


def parse_options(
    options: list[dict] | None,
) -> list[CurriculumOptionRead]:
    return [
        CurriculumOptionRead(
            itinerary=option["itinerario"],
            name=option["nombre"],
            prerequisite_code=option["previo"],
            prerequisite_name=option["nombre_previo"],
        )
        for option in options or []
    ]


class CurriculumService:
    def __init__(self, db: Session):
        self.db = db

    def get_plan(
        self,
        plan_id: UUID,
    ) -> StudyPlan:
        return get_study_plan(self.db, plan_id)

    def available_itineraries(
        self,
        plan_id: UUID,
    ) -> list[int]:
        view = itinerary_view.c

        statement = (
            select(view.itinerario)
            .where(view.plan_id == plan_id)
            .distinct()
            .order_by(view.itinerario)
        )

        return list(self.db.scalars(statement))

    def list_plans(
        self,
        *,
        program_code: str | None = None,
        delivery_mode_id: UUID | None = None,
        active_only: bool = False,
        offset: int = 0,
        limit: int = 20,
    ) -> CurriculumListRead:
        statement = (
            select(StudyPlan)
            .join(StudyPlan.program)
        )

        if program_code:
            statement = statement.where(
                AcademicProgram.code
                == program_code.strip().upper()
            )

        if delivery_mode_id:
            statement = statement.where(
                StudyPlan.delivery_mode_id
                == delivery_mode_id
            )

        if active_only:
            statement = statement.where(
                StudyPlan.is_active.is_(True)
            )

        total = self.db.scalar(
            select(func.count()).select_from(
                statement.subquery()
            )
        ) or 0

        statement = (
            statement
            .order_by(
                AcademicProgram.code,
                StudyPlan.version,
                StudyPlan.id,
            )
            .offset(offset)
            .limit(limit)
        )

        plans = list(self.db.scalars(statement))

        summaries = self._build_summaries(plans)

        return CurriculumListRead(
            total=total,
            offset=offset,
            limit=limit,
            items=summaries,
        )

    def _build_summaries(
        self,
        plans: list[StudyPlan],
    ) -> list[CurriculumSummaryRead]:
        if not plans:
            return []

        plan_ids = [plan.id for plan in plans]

        statement = select(curriculum_view).where(
            curriculum_view.c.plan_id.in_(plan_ids)
        )

        rows = self.db.execute(statement).mappings().all()

        grouped = defaultdict(list)

        for row in rows:
            grouped[row["plan_id"]].append(row)

        summaries = []

        for plan in plans:
            plan_rows = grouped[plan.id]

            itineraries = {
                option["itinerario"]
                for row in plan_rows
                for option in row["opciones"] or []
            }

            totals = CurriculumTotalsRead(
                total_courses=len(plan_rows),
                total_credits=complete_sum(
                    [row["creditos"] for row in plan_rows]
                ),
                total_hours=complete_sum(
                    [row["horas"] for row in plan_rows]
                ),
            )

            summaries.append(
                CurriculumSummaryRead(
                    plan=CurriculumPlanRead.model_validate(
                        plan
                    ),
                    totals=totals,
                    available_itineraries=sorted(
                        itineraries
                    ),
                    courses_with_group=sum(
                        row["grupo"] is not None
                        for row in plan_rows
                    ),
                    courses_with_unit=sum(
                        row["unidad"] is not None
                        for row in plan_rows
                    ),
                    prerequisite_count=sum(
                        len(row["prerrequisitos"] or [])
                        for row in plan_rows
                    ),
                )
            )

        return summaries

    def _load_courses(
        self,
        plan_id: UUID,
        itinerary: int | None = None,
    ) -> list[CurriculumCourseRead]:
        source = (
            itinerary_view
            if itinerary is not None
            else curriculum_view
        )

        statement = select(source).where(
            source.c.plan_id == plan_id
        )

        if itinerary is not None:
            statement = statement.where(
                source.c.itinerario == itinerary
            )

        statement = statement.order_by(
            source.c.ciclo.asc().nulls_last(),
            source.c.codigo,
        )

        rows = self.db.execute(
            statement
        ).mappings().all()

        course_names = {
            row["codigo"]: row["asignatura"]
            for row in rows
        }

        courses = []

        for row in rows:
            prerequisites = []

            for code in row["prerrequisitos"] or []:
                if code not in course_names:
                    raise CurriculumError(
                        f"Prerrequisito no disponible: {code}."
                    )

                prerequisites.append(
                    CurriculumPrerequisiteRead(
                        code=code,
                        name=course_names[code],
                    )
                )

            courses.append(
                CurriculumCourseRead(
                    id=row["curso_id"],
                    code=row["codigo"],
                    name=row["asignatura"],
                    cycle=row["ciclo"],
                    credits=row["creditos"],
                    hours=row["horas"],
                    curricular_group=row["grupo"],
                    curricular_unit=row["unidad"],
                    prerequisites=prerequisites,
                    options=parse_options(
                        row.get("opciones")
                    ),
                )
            )

        return courses

    def detail(
        self,
        plan_id: UUID,
        *,
        cycle: int | None = None,
        itinerary: int | None = None,
    ) -> CurriculumDetailRead:
        plan = self.get_plan(plan_id)

        available = self.available_itineraries(
            plan_id
        )

        if itinerary is not None:
            if itinerary not in available:
                raise CurriculumError(
                    "El itinerario no pertenece a esta malla."
                )

        if cycle is not None:
            if cycle < 1:
                raise CurriculumError(
                    "El ciclo debe ser positivo."
                )

            if plan.cycle_count and cycle > plan.cycle_count:
                raise CurriculumError(
                    "El ciclo supera el máximo de la malla."
                )

        courses = self._load_courses(
            plan_id,
            itinerary,
        )

        if itinerary is not None:
            expected_count = self.db.scalar(
                select(func.count())
                .select_from(curriculum_view)
                .where(
                    curriculum_view.c.plan_id == plan_id
                )
            )

            if len(courses) != expected_count:
                raise CurriculumError(
                    "El itinerario tiene asignaturas "
                    "pendientes de configuración."
                )

        if cycle is not None:
            courses = [
                course
                for course in courses
                if course.cycle == cycle
            ]

        grouped = defaultdict(list)

        for course in courses:
            grouped[course.cycle].append(course)

        ordered_cycles = sorted(
            grouped,
            key=lambda value: (
                value is None,
                value or 0,
            ),
        )

        cycles = [
            CurriculumCycleRead(
                cycle=number,
                totals=calculate_totals(
                    grouped[number]
                ),
                courses=grouped[number],
            )
            for number in ordered_cycles
        ]

        return CurriculumDetailRead(
            plan=CurriculumPlanRead.model_validate(plan),
            totals=calculate_totals(courses),
            available_itineraries=available,
            selected_itinerary=itinerary,
            selected_cycle=cycle,
            cycles=cycles,
        )
