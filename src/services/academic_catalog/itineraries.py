from collections import defaultdict
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.curriculum import curriculum_view
from src.schemas.curriculum import (
    CurriculumItineraryCourseRead,
    CurriculumItineraryListRead,
    CurriculumItineraryRead,
)
from src.services.academic_catalog.service import (
    get_study_plan,
)


class ItineraryService:
    def __init__(self, db: Session):
        self.db = db

    def list_by_plan(
        self,
        plan_id: UUID,
    ) -> CurriculumItineraryListRead:
        plan = get_study_plan(
            self.db,
            plan_id,
        )

        view = curriculum_view.c

        statement = (
            select(curriculum_view)
            .where(
                view.plan_id == plan_id,
                view.opciones.is_not(None),
            )
            .order_by(
                view.ciclo,
                view.codigo,
            )
        )

        rows = self.db.execute(
            statement
        ).mappings().all()

        grouped = defaultdict(list)

        for row in rows:
            for option in row["opciones"] or []:
                itinerary = option["itinerario"]

                grouped[itinerary].append(
                    CurriculumItineraryCourseRead(
                        course_id=row["curso_id"],
                        cycle=row["ciclo"],
                        code=row["codigo"],
                        name=option["nombre"],
                        credits=row["creditos"],
                        hours=row["horas"],
                        prerequisite_code=option["previo"],
                        prerequisite_name=option[
                            "nombre_previo"
                        ],
                    )
                )

        itineraries = [
            CurriculumItineraryRead(
                itinerary=number,
                courses=grouped[number],
            )
            for number in sorted(grouped)
        ]

        return CurriculumItineraryListRead(
            study_plan_id=plan.id,
            version=plan.version,
            total_itineraries=len(itineraries),
            itineraries=itineraries,
        )
