from datetime import datetime
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    model_validator,
)

from src.enums import TicCallStatus
from src.schemas.common import CatalogCode, LongText


class TicCallCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    academic_period_id: UUID
    survey_version_id: UUID

    code: CatalogCode
    name: LongText

    opens_at: AwareDatetime | None = None
    closes_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def validate_dates(self):
        if (
            self.opens_at is not None
            and self.closes_at is not None
            and self.closes_at <= self.opens_at
        ):
            raise ValueError(
                "La fecha de cierre debe ser posterior a la fecha de apertura."
            )

        return self


class TicCallRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    academic_period_id: UUID
    survey_version_id: UUID

    code: str
    name: str

    opens_at: datetime | None
    closes_at: datetime | None

    status: TicCallStatus
    created_at: datetime
