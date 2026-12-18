from datetime import datetime
from uuid import UUID

from src.enums import ImportDocumentRole
from src.schemas.academic_base import InputModel, ReadModel


class DocumentImportItemCreate(InputModel):
    document_version_id: UUID
    document_role: ImportDocumentRole


class DocumentImportItemRead(ReadModel):
    id: UUID
    import_id: UUID
    position: int
    document_version_id: UUID
    document_role: ImportDocumentRole
    created_at: datetime
