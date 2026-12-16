from datetime import date
from typing import Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    model_validator,
)

from src.schemas.common import LongText, MediumText, PositiveSmallInteger, ShortText

ProgramCode = ShortText
ProgramName = LongText
StudyPlanVersion = ShortText
DeliveryMode = MediumText
CycleCount = PositiveSmallInteger


class StudyPlanCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    program_code: ProgramCode
    program_name: ProgramName
    version: StudyPlanVersion
    delivery_mode: DeliveryMode
    cycle_count: CycleCount | None = None
    valid_from: date
    valid_until: date | None = None

    @model_validator(mode="after")
    def validate_validity(self) -> Self:
        if self.valid_until is not None and self.valid_until < self.valid_from:
            raise ValueError("valid_until must be greater than or equal to valid_from.")

        return self


class StudyPlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    program_code: str
    program_name: str
    version: str

    delivery_mode: str | None

    cycle_count: int | None
    valid_from: date
    valid_until: date | None
