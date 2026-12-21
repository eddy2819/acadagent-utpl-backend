"""Integrate curriculum catalog, itineraries and academic views."""

from alembic import op


revision = "e71c82a64b30"
down_revision = "d92a4e6b810f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    create_schema()
    create_options()
    create_curricular_units()
    preserve_existing_units()
    create_indexes()
    create_curriculum_view()
    create_itinerary_view()


def create_schema() -> None:
    op.execute("""
        CREATE SCHEMA IF NOT EXISTS tic_consulta
    """)


def create_options() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS tic_consulta.opciones (
            curso UUID NOT NULL
                REFERENCES public.study_plan_courses(id)
                ON DELETE CASCADE,

            itinerario SMALLINT NOT NULL,

            nombre TEXT NOT NULL,

            previo UUID NOT NULL
                REFERENCES public.study_plan_courses(id),

            PRIMARY KEY (curso, itinerario)
        )
    """)

    op.execute("""
        ALTER TABLE tic_consulta.opciones
        DROP CONSTRAINT IF EXISTS opciones_itinerario_check
    """)

    op.execute("""
        ALTER TABLE tic_consulta.opciones
        ADD CONSTRAINT opciones_itinerario_check
        CHECK (itinerario > 0)
    """)

    op.execute("""
        ALTER TABLE tic_consulta.opciones
        ADD CONSTRAINT ck_opciones_nombre
        CHECK (length(trim(nombre)) > 0)
    """)

    op.execute("""
        ALTER TABLE tic_consulta.opciones
        ADD CONSTRAINT ck_opciones_distinct_course
        CHECK (curso <> previo)
    """)


def create_curricular_units() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS tic_consulta.unidades (
            curso UUID PRIMARY KEY
                REFERENCES public.study_plan_courses(id)
                ON DELETE CASCADE,

            nombre TEXT NOT NULL,

            CONSTRAINT ck_unidades_nombre
                CHECK (length(trim(nombre)) > 0)
        )
    """)


def preserve_existing_units() -> None:
    op.execute("""
        DO $$
        BEGIN
            IF to_regclass('tic_consulta.mallas') IS NOT NULL THEN

                INSERT INTO tic_consulta.unidades (
                    curso,
                    nombre
                )
                SELECT
                    c.id,
                    m.unidad
                FROM tic_consulta.mallas m

                JOIN public.study_plan_courses c
                    ON c.study_plan_id = m.plan_id
                    AND c.code = m.codigo

                WHERE m.unidad IS NOT NULL

                ON CONFLICT (curso) DO NOTHING;

            END IF;
        END
        $$;
    """)


def create_indexes() -> None:
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_curriculum_plan_cycle
        ON public.study_plan_courses (
            study_plan_id,
            cycle,
            code
        )
    """)

    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_curriculum_options_previous
        ON tic_consulta.opciones (previo)
    """)

    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_curriculum_options_itinerary
        ON tic_consulta.opciones (itinerario)
    """)


def create_curriculum_view() -> None:
    op.execute("""
        CREATE OR REPLACE VIEW tic_consulta.mallas AS

        SELECT
            p.id AS plan_id,
            p.version,
            p.is_active AS activo,

            c.cycle AS ciclo,
            c.code AS codigo,
            c.name AS asignatura,
            c.credits AS creditos,
            c.hours AS horas,
            c.curricular_group AS grupo,

            u.nombre AS unidad,

            ARRAY(
                SELECT previous_course.code

                FROM public.course_prerequisites prerequisite

                JOIN public.study_plan_courses previous_course
                    ON previous_course.id =
                       prerequisite.prerequisite_id

                WHERE prerequisite.course_id = c.id
                  AND prerequisite.study_plan_id = p.id

                ORDER BY previous_course.code
            ) AS prerrequisitos,

            (
                SELECT jsonb_agg(
                    jsonb_build_object(
                        'itinerario', option.itinerario,
                        'nombre', option.nombre,
                        'previo', previous_course.code,
                        'nombre_previo',
                        COALESCE(
                            previous_option.nombre,
                            previous_course.name
                        )
                    )
                    ORDER BY option.itinerario
                )

                FROM tic_consulta.opciones option

                JOIN public.study_plan_courses previous_course
                    ON previous_course.id = option.previo
                    AND previous_course.study_plan_id = p.id

                LEFT JOIN tic_consulta.opciones previous_option
                    ON previous_option.curso = previous_course.id
                    AND previous_option.itinerario =
                        option.itinerario

                WHERE option.curso = c.id
            ) AS opciones,

            c.id AS curso_id,
            p.program_id AS programa_id,
            p.delivery_mode_id AS modalidad_id,

            program.code AS programa_codigo,
            program.name AS programa_nombre,
            modality.name AS modalidad_nombre

        FROM public.study_plans p

        JOIN public.study_plan_courses c
            ON c.study_plan_id = p.id

        JOIN public.academic_programs program
            ON program.id = p.program_id

        LEFT JOIN public.delivery_modes modality
            ON modality.id = p.delivery_mode_id

        LEFT JOIN tic_consulta.unidades u
            ON u.curso = c.id
    """)


def create_itinerary_view() -> None:
    op.execute("""
        CREATE OR REPLACE VIEW tic_consulta.recorridos AS

        WITH available_itineraries AS (
            SELECT DISTINCT
                course.study_plan_id AS plan_id,
                option.itinerario::integer AS itinerario

            FROM tic_consulta.opciones option

            JOIN public.study_plan_courses course
                ON course.id = option.curso
        )

        SELECT
            curriculum.plan_id,
            curriculum.version,
            route.itinerario,

            curriculum.ciclo,
            curriculum.codigo,

            COALESCE(
                selected_option.nombre,
                curriculum.asignatura
            ) AS asignatura,

            curriculum.creditos,
            curriculum.horas,
            curriculum.grupo,
            curriculum.unidad,

            CASE
                WHEN selected_option.curso IS NOT NULL
                THEN ARRAY[previous_course.code]

                ELSE curriculum.prerrequisitos
            END AS prerrequisitos,

            curriculum.curso_id,
            curriculum.programa_id,
            curriculum.modalidad_id,

            curriculum.programa_codigo,
            curriculum.programa_nombre,
            curriculum.modalidad_nombre,

            curriculum.activo

        FROM tic_consulta.mallas curriculum

        JOIN available_itineraries route
            ON route.plan_id = curriculum.plan_id

        LEFT JOIN tic_consulta.opciones selected_option
            ON selected_option.curso = curriculum.curso_id
            AND selected_option.itinerario =
                route.itinerario

        LEFT JOIN public.study_plan_courses previous_course
            ON previous_course.id = selected_option.previo
            AND previous_course.study_plan_id =
                curriculum.plan_id

        WHERE curriculum.opciones IS NULL

           OR (
               selected_option.curso IS NOT NULL
               AND previous_course.id IS NOT NULL
           )
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Esta migración integra estructuras académicas "
        "preexistentes. La reversión requiere restaurar "
        "las definiciones anteriores de forma controlada."
    )
