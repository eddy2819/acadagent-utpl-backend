from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class AcademicSource(Base):
    __tablename__ = "academic_sources"
    __table_args__ = (
        CheckConstraint(
            "valid_until IS NULL OR valid_until > authorized_at",
            name="ck_academic_sources_valid_until_1",
        ),
        CheckConstraint(
            "document_version_id IS NOT NULL OR institutional_reference IS NOT NULL",
            name="ck_academic_sources_document_version_i_2",
        ),
        CheckConstraint("origin ~ '[^[:space:]]'", name="ck_academic_sources_origin_3"),
        CheckConstraint(
            "institutional_reference ~ '[^[:space:]]'",
            name="ck_academic_sources_institutional_refe_4",
        ),
        Index("ix_academic_sources_document_version_i_5", "document_version_id"),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    origin: Mapped[str] = mapped_column(Text)
    document_version_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("document_versions.id", ondelete="RESTRICT")
    )
    institutional_reference: Mapped[str | None] = mapped_column(Text)
    authorized_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
