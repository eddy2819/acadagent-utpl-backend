from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class DocumentArtifact(Base):
    __tablename__ = "document_artifacts"
    __table_args__ = (
        UniqueConstraint("bucket", "object_key", name="uq_document_artifacts_bucket_1"),
        UniqueConstraint(
            "processing_id",
            "artifact_type",
            "schema_version",
            name="uq_document_artifacts_processing_id_2",
        ),
        CheckConstraint("size_bytes > 0", name="ck_document_artifacts_size_bytes_3"),
        CheckConstraint(
            "artifact_type ~ '[^[:space:]]'",
            name="ck_document_artifacts_artifact_type_4",
        ),
        CheckConstraint(
            "bucket ~ '[^[:space:]]'", name="ck_document_artifacts_bucket_5"
        ),
        CheckConstraint(
            "object_key ~ '[^[:space:]]'", name="ck_document_artifacts_object_key_6"
        ),
        CheckConstraint(
            "sha256 ~ '^[0-9a-f]{64}$'", name="ck_document_artifacts_sha256_7"
        ),
        CheckConstraint(
            "mime_type ~ '[^[:space:]]'", name="ck_document_artifacts_mime_type_8"
        ),
        CheckConstraint(
            "schema_version ~ '[^[:space:]]'",
            name="ck_document_artifacts_schema_version_9",
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    processing_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("document_processings.id", ondelete="RESTRICT")
    )
    artifact_type: Mapped[str] = mapped_column(Text)
    bucket: Mapped[str] = mapped_column(Text)
    object_key: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(Text)
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    mime_type: Mapped[str] = mapped_column(Text)
    schema_version: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
