from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy import (
    Enum as SqlEnum,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from src.enums import ProcessingAttemptStatus


class DocumentProcessing(Base):
    __tablename__ = "document_processings"

    __table_args__ = (
        UniqueConstraint(
            "document_version_id",
            "stage",
            "attempt_number",
            name="uq_document_processings_version_stage_attempt",
        ),
        # Permite referenciar conjuntamente el procesamiento
        # y su versión documental desde los fragmentos.
        UniqueConstraint(
            "id",
            "document_version_id",
            name="uq_document_processings_id_version",
        ),
        CheckConstraint(
            "attempt_number >= 1",
            name="ck_document_processings_attempt_positive",
        ),
        CheckConstraint(
            "length(trim(stage)) > 0",
            name="ck_document_processings_stage_not_blank",
        ),
        CheckConstraint(
            "length(trim(tool_name)) > 0",
            name="ck_document_processings_tool_not_blank",
        ),
        CheckConstraint(
            "length(trim(tool_version)) > 0",
            name="ck_document_processings_tool_version_not_blank",
        ),
        CheckConstraint(
            "finished_at IS NULL OR "
            "(started_at IS NOT NULL AND finished_at >= started_at)",
            name="ck_document_processings_time_order",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    document_version_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("document_versions.id", ondelete="RESTRICT"),
        nullable=False,
    )

    stage: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    attempt_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    tool_name: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    tool_version: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    status: Mapped[ProcessingAttemptStatus] = mapped_column(
        SqlEnum(
            ProcessingAttemptStatus,
            name="ck_document_processings_status",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda items: [item.value for item in items],
        ),
        default=ProcessingAttemptStatus.PENDING,
        server_default=ProcessingAttemptStatus.PENDING.value,
        nullable=False,
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    error_code: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
