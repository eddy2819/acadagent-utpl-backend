from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.enums import ProfileDomainUsage
from src.schemas.common import LongText


class TicProfileDomainCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domain_id: UUID
    usage_type: ProfileDomainUsage
    other_detail: LongText | None = None


class TicProfileDomainRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    profile_id: UUID
    domain_id: UUID
    usage_type: ProfileDomainUsage
    other_detail: str | None
    created_at: datetime
