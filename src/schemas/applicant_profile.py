from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import LongText, MediumText, ShortText

InstitutionalCode = MediumText
AffiliationType = ShortText


class ApplicantProfileCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: LongText | None = None
    institutional_code: InstitutionalCode | None = None
    affiliation_type: AffiliationType | None = None


class ApplicantProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: LongText | None = None
    institutional_code: InstitutionalCode | None = None
    affiliation_type: AffiliationType | None = None


class ApplicantProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: UUID
    full_name: str | None = None
    institutional_code: str | None
    affiliation_type: str | None
    updated_at: datetime
