"""Columnas compartidas de los catálogos académicos y sus registros."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, String, func, true
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, declared_attr, mapped_column


def enum_type(enum, name):
    return SqlEnum(
        enum,
        name=name,
        native_enum=False,
        create_constraint=True,
        validate_strings=True,
        values_callable=lambda items: [item.value for item in items],
    )


class Timestamps:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class CatalogEntry(Timestamps):
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(String(1000))
    is_active: Mapped[bool] = mapped_column(server_default=true())

    @declared_attr.directive
    def __table_args__(cls):
        return (
            CheckConstraint(
                "code ~ '^[A-Z0-9][A-Z0-9_-]*$'", name=f"ck_{cls.__tablename__}_code"
            ),
            CheckConstraint(
                "length(trim(name))>0", name=f"ck_{cls.__tablename__}_name"
            ),
        )
