from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import (
    MediumText,
    NonBlankText,
    ShortText,
)


class AcademicDomainCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: ShortText
    name: MediumText
    description: NonBlankText | None = None


class AcademicDomainRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    description: str | None
    is_active: bool
    created_at: datetime
