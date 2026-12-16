from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import MediumText, ShortText

InstitutionalCode = MediumText
AffiliationType = ShortText


class ApplicantProfileCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    institutional_code: InstitutionalCode | None = None
    affiliation_type: AffiliationType | None = None


class ApplicantProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    institutional_code: InstitutionalCode | None = None
    affiliation_type: AffiliationType | None = None


class ApplicantProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: UUID
    institutional_code: str | None
    affiliation_type: str | None
    updated_at: datetime
