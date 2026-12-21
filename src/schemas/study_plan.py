from datetime import date, datetime
from typing import Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    model_validator,
)

from src.schemas.common import (
    CatalogCode,
    LongText,
    MediumText,
    PositiveSmallInteger,
    ShortText,
)

ProgramCode = CatalogCode
ProgramName = LongText
StudyPlanVersion = ShortText
DeliveryMode = MediumText
CycleCount = PositiveSmallInteger


class PlanFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: StudyPlanVersion
    graduation_language_requirement: ShortText | None = None
    cycle_count: CycleCount | None = None
    valid_from: date
    valid_until: date | None = None

    admission_from: date | None = None
    admission_until: date | None = None

    @model_validator(mode="after")
    def validate_validity(self) -> Self:
        if self.valid_until is not None and self.valid_until < self.valid_from:
            raise ValueError("valid_until must be greater than or equal to valid_from.")

        if (
            self.admission_from
            and self.admission_until
            and self.admission_until < self.admission_from
        ):
            raise ValueError("El fin de admisión no puede preceder al inicio.")
        return self


class StudyPlanCreate(PlanFields):
    """Contrato por código del catálogo inicial."""

    program_code: ProgramCode
    program_name: ProgramName
    delivery_mode: DeliveryMode


class StudyPlanByIdCreate(PlanFields):
    program_id: UUID
    delivery_mode_id: UUID


class StudyPlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    program_code: str
    program_name: str
    version: str
    graduation_language_requirement: str | None = None

    delivery_mode: str | None

    cycle_count: int | None
    valid_from: date
    valid_until: date | None
    program_id: UUID
    delivery_mode_id: UUID | None
    admission_from: date | None
    admission_until: date | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
