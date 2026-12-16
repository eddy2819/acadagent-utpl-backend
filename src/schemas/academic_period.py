from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, model_validator

from src.schemas.common import CatalogCode, MediumText


class AcademicPeriodCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: CatalogCode
    name: MediumText
    start_date: date
    end_date: date

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date <= self.start_date:
            raise ValueError(
                "La fecha de finalización debe ser posterior a la fecha de inicio."
            )

        return self


class AcademicPeriodRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    start_date: date
    end_date: date
    is_active: bool
    created_at: datetime
