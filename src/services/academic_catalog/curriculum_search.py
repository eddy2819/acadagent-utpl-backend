from uuid import UUID

from sqlalchemy import (
    Integer,
    cast,
    func,
    literal,
    or_,
    select,
    union_all,
)
from sqlalchemy.orm import Session

from src.models.curriculum import (
    curriculum_options,
    curriculum_view,
)
from src.schemas.curriculum_search import (
    CurriculumSearchItem,
    CurriculumSearchRead,
)
from src.services.academic_catalog.curriculum import (
    # pyrefly: ignore[missing-module-attribute]
    CurriculumError,
)


ACCENTED = "áéíóúüñ"
UNACCENTED = "aeiouun"


def normalize_sql(column):
    return func.translate(
        func.lower(column),
        ACCENTED,
        UNACCENTED,
    )


def normalize_query(value: str) -> str:
    return value.strip().lower().translate(
        str.maketrans(
            ACCENTED,
            UNACCENTED,
        )
    )


class CurriculumSearchService:
    def __init__(self, db: Session):
        self.db = db

    def _source(self):
        curriculum = curriculum_view.c
        options = curriculum_options.c

        common_columns = [
            curriculum.plan_id.label("study_plan_id"),
            curriculum.version,
            curriculum.programa_codigo.label(
                "program_code"
            ),
            curriculum.programa_nombre.label(
                "program_name"
            ),
            curriculum.modalidad_nombre.label(
                "delivery_mode"
            ),
            curriculum.curso_id.label("course_id"),
            curriculum.codigo.label("code"),
            curriculum.ciclo.label("cycle"),
            curriculum.creditos.label("credits"),
            curriculum.horas.label("hours"),
            curriculum.grupo.label("curricular_group"),
            curriculum.unidad.label("curricular_unit"),
            curriculum.activo.label("is_active"),
        ]

        regular_courses = (
            select(
                *common_columns,
                curriculum.asignatura.label("name"),
                cast(
                    literal(None),
                    Integer,
                ).label("itinerary"),
            )
            .select_from(curriculum_view)
            .where(
                curriculum.opciones.is_(None)
            )
        )

        itinerary_courses = (
            select(
                *common_columns,
                options.nombre.label("name"),
                cast(
                    options.itinerario,
                    Integer,
                ).label("itinerary"),
            )
            .select_from(
                curriculum_view.join(
                    curriculum_options,
                    curriculum.curso_id == options.curso,
                )
            )
        )

        return union_all(
            regular_courses,
            itinerary_courses,
        ).subquery("searchable_courses")

    def search(
        self,
        query: str,
        *,
        program_code: str | None = None,
        plan_id: UUID | None = None,
        cycle: int | None = None,
        itinerary: int | None = None,
        active_only: bool = False,
        offset: int = 0,
        limit: int = 20,
    ) -> CurriculumSearchRead:
        normalized = normalize_query(query)

        if len(normalized) < 2:
            raise CurriculumError(
                "La búsqueda requiere al menos dos caracteres."
            )

        source = self._source()
        columns = source.c

        statement = select(source).where(
            or_(
                normalize_sql(columns.name).contains(
                    normalized,
                    autoescape=True,
                ),
                normalize_sql(columns.code).contains(
                    normalized,
                    autoescape=True,
                ),
                normalize_sql(
                    columns.curricular_group
                ).contains(
                    normalized,
                    autoescape=True,
                ),
            )
        )

        if program_code:
            statement = statement.where(
                columns.program_code
                == program_code.strip().upper()
            )

        if plan_id:
            statement = statement.where(
                columns.study_plan_id == plan_id
            )

        if cycle is not None:
            statement = statement.where(
                columns.cycle == cycle
            )

        if itinerary is not None:
            statement = statement.where(
                columns.itinerary == itinerary
            )

        if active_only:
            statement = statement.where(
                columns.is_active.is_(True)
            )

        total = self.db.scalar(
            select(func.count()).select_from(
                statement.subquery()
            )
        ) or 0

        statement = (
            statement
            .order_by(
                columns.program_code,
                columns.version,
                columns.cycle,
                columns.code,
                columns.itinerary,
                columns.study_plan_id,
            )
            .offset(offset)
            .limit(limit)
        )

        rows = self.db.execute(
            statement
        ).mappings().all()

        items = [
            CurriculumSearchItem.model_validate(row)
            for row in rows
        ]

        return CurriculumSearchRead(
            query=query.strip(),
            total=total,
            offset=offset,
            limit=limit,
            items=items,
        )
