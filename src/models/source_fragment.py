from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class SourceFragment(Base):
    __tablename__ = "source_fragments"

    __table_args__ = (
        UniqueConstraint(
            "processing_id", "sequence_number", name="uq_fragment_processing_sequence"
        ),
        ForeignKeyConstraint(
            ["processing_id", "document_version_id"],
            [
                "document_processings.id",
                "document_processings.document_version_id",
            ],
            name="fk_source_fragments_processing_version",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "sequence_number >= 1",
            name="ck_source_fragments_sequence_positive",
        ),
        CheckConstraint(
            "page_start IS NULL OR page_start >= 1",
            name="ck_source_fragments_page_start_positive",
        ),
        CheckConstraint(
            "page_end IS NULL OR (page_start IS NOT NULL AND page_end >= page_start)",
            name="ck_source_fragments_page_range",
        ),
        CheckConstraint(
            "locator IS NULL OR length(trim(locator)) > 0",
            name="ck_source_fragments_locator_not_blank",
        ),
        CheckConstraint(
            "page_start IS NOT NULL OR locator IS NOT NULL",
            name="ck_source_fragments_location_required",
        ),
        CheckConstraint(
            "length(trim(text)) > 0",
            name="ck_source_fragments_text_not_blank",
        ),
        CheckConstraint(
            "text_sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_source_fragments_text_sha256",
        ),
        CheckConstraint(
            "length(trim(extractor_version)) > 0",
            name="ck_source_fragments_extractor_not_blank",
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
        index=True,
    )

    processing_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )

    page_start: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    page_end: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    locator: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    sequence_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    text_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    extractor_version: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
