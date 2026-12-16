from datetime import datetime
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict

from src.schemas.common import NonBlankText


class AcademicSourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    origin: str
    document_version_id: UUID | None
    institutional_reference: str | None
    authorized_at: datetime
    valid_until: datetime | None


class AcademicSourceRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    origin: NonBlankText
    document_version_id: UUID | None = None
    institutional_reference: NonBlankText | None = None
    authorized_at: AwareDatetime
    valid_until: AwareDatetime | None = None
