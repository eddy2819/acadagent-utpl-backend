from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy import (
    Enum as SqlEnum,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from src.enums import DocumentProcessingStatus


class DocumentVersion(Base):
    __tablename__ = "document_versions"

    __table_args__ = (
        UniqueConstraint("id", "uploaded_by", name="uq_document_version_owner"),
        UniqueConstraint(
            "document_id",
            "version_number",
            name="uq_document_versions_document_number",
        ),
        UniqueConstraint(
            "bucket",
            "object_key",
            name="uq_document_versions_storage_object",
        ),
        CheckConstraint(
            "version_number >= 1",
            name="ck_document_versions_number_positive",
        ),
        CheckConstraint(
            "size_bytes > 0",
            name="ck_document_versions_size_positive",
        ),
        CheckConstraint(
            "sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_document_versions_sha256",
        ),
        CheckConstraint(
            "length(trim(bucket)) > 0",
            name="ck_document_versions_bucket_not_blank",
        ),
        CheckConstraint(
            "length(trim(object_key)) > 0",
            name="ck_document_versions_object_key_not_blank",
        ),
        CheckConstraint(
            "length(trim(mime_type)) > 0",
            name="ck_document_versions_mime_type_not_blank",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    document_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("documents.id", ondelete="RESTRICT"),
        nullable=False,
    )

    uploaded_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    version_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    bucket: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    object_key: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    mime_type: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    size_bytes: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    processing_status: Mapped[DocumentProcessingStatus] = mapped_column(
        SqlEnum(
            DocumentProcessingStatus,
            name="ck_document_versions_processing_status",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda items: [item.value for item in items],
        ),
        default=DocumentProcessingStatus.PENDING,
        server_default=DocumentProcessingStatus.PENDING.value,
        nullable=False,
        index=True,
    )

    is_scanned: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    language_bcp47: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    processing_updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
