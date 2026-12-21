from sqlalchemy import (
    Boolean,
    Column,
    Integer,
    MetaData,
    Numeric,
    SmallInteger,
    Table,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB


SCHEMA = "tic_consulta"

curriculum_metadata = MetaData(schema=SCHEMA)


curriculum_options = Table(
    "opciones",
    curriculum_metadata,

    Column(
        "curso",
        Uuid,
        primary_key=True,
    ),
    Column(
        "itinerario",
        SmallInteger,
        primary_key=True,
    ),
    Column(
        "nombre",
        Text,
        nullable=False,
    ),
    Column(
        "previo",
        Uuid,
        nullable=False,
    ),
)


curriculum_units = Table(
    "unidades",
    curriculum_metadata,

    Column(
        "curso",
        Uuid,
        primary_key=True,
    ),
    Column(
        "nombre",
        Text,
        nullable=False,
    ),
)


def common_columns() -> list[Column]:
    return [
        Column("plan_id", Uuid, nullable=False),
        Column("version", Text, nullable=False),
        Column("activo", Boolean, nullable=False),

        Column("curso_id", Uuid, nullable=False),

        Column("programa_id", Uuid, nullable=False),
        Column("programa_codigo", Text, nullable=False),
        Column("programa_nombre", Text, nullable=False),

        Column("modalidad_id", Uuid),
        Column("modalidad_nombre", Text),

        Column("ciclo", SmallInteger),
        Column("codigo", Text, nullable=False),
        Column("asignatura", Text, nullable=False),

        Column("creditos", Numeric),
        Column("horas", Numeric),

        Column("grupo", Text),
        Column("unidad", Text),

        Column("prerrequisitos", ARRAY(Text)),
    ]


curriculum_view = Table(
    "mallas",
    curriculum_metadata,

    *common_columns(),

    Column("opciones", JSONB),

    info={"is_view": True},
)


itinerary_view = Table(
    "recorridos",
    curriculum_metadata,

    *common_columns(),

    Column(
        "itinerario",
        Integer,
        nullable=False,
    ),

    info={"is_view": True},
)
