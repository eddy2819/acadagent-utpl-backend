from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (
        UniqueConstraint(
            "execution_id", "report_type", "version", name="uq_reports_execution_id_1"
        ),
        UniqueConstraint("id", "execution_id", name="uq_reports_id_2"),
        CheckConstraint(
            "report_type ~ '[^[:space:]]'", name="ck_reports_report_type_3"
        ),
        CheckConstraint("version > 0", name="ck_reports_version_4"),
        CheckConstraint("summary ~ '[^[:space:]]'", name="ck_reports_summary_5"),
        CheckConstraint(
            "jsonb_typeof(content) = 'object'", name="ck_reports_jsonb_typeof_6"
        ),
        CheckConstraint(
            "content_schema_version > 0", name="ck_reports_content_schema_ver_7"
        ),
        Index("ix_reports_document_version_i_8", "document_version_id"),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    execution_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("executions.id", ondelete="RESTRICT")
    )
    document_version_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("document_versions.id", ondelete="RESTRICT")
    )
    report_type: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer)
    summary: Mapped[str] = mapped_column(Text)
    content: Mapped[dict] = mapped_column(JSONB(none_as_null=True))
    content_schema_version: Mapped[int] = mapped_column(Integer)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
