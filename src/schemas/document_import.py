from datetime import datetime
from uuid import UUID

from src.enums import DocumentImportStatus
from src.schemas.academic_base import InputModel, TimestampRead
from src.schemas.case_file import SupportedProcessType


class DocumentImportCreate(InputModel):
    process_type: SupportedProcessType


class DocumentImportRead(TimestampRead):
    id: UUID
    process_type: SupportedProcessType
    status: DocumentImportStatus
    expires_at: datetime
    confirmed_at: datetime | None
    submission_id: UUID | None
    case_file_id: UUID | None
    error_code: str | None
