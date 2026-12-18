from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from src.enums import ImportDocumentRole
from src.models.academic_base import enum_type


class DocumentImportItem(Base):
    __tablename__ = "document_import_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["import_id", "user_id"],
            ["document_imports.id", "document_imports.user_id"],
            ondelete="CASCADE",
            name="fk_item_import_owner",
        ),
        ForeignKeyConstraint(
            ["document_version_id", "user_id"],
            ["document_versions.id", "document_versions.uploaded_by"],
            ondelete="RESTRICT",
            name="fk_item_version_owner",
        ),
        UniqueConstraint("import_id", "position", name="uq_import_item_position"),
        UniqueConstraint(
            "import_id", "document_version_id", name="uq_import_item_version"
        ),
        CheckConstraint("position>=1", name="ck_item_position"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    import_id: Mapped[UUID]
    user_id: Mapped[UUID]
    document_version_id: Mapped[UUID] = mapped_column(index=True)
    document_role: Mapped[ImportDocumentRole] = mapped_column(
        enum_type(ImportDocumentRole, "ck_item_role")
    )
    position: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
