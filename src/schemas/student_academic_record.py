from datetime import date, datetime
from typing import Self
from uuid import UUID

from pydantic import StrictBool, model_validator

from src.enums import (
    AcademicDataSource,
    AcademicRecordStatus,
    AcademicVerificationStatus,
    PlanIdentificationMethod,
)
from src.schemas.academic_base import InputModel, TimestampRead
from src.schemas.common import PositiveSmallInteger


class StudentAcademicRecordCreate(InputModel):
    study_plan_id: UUID
    admission_period_id: UUID | None = None
    current_cycle: PositiveSmallInteger | None = None
    started_at: date | None = None
    is_primary: StrictBool = False


class StudentAcademicRecordUpdate(InputModel):
    admission_period_id: UUID | None = None
    current_cycle: PositiveSmallInteger | None = None
    is_primary: StrictBool | None = None

    @model_validator(mode="after")
    def validate_patch(self) -> Self:
        if not self.model_fields_set or (
            "is_primary" in self.model_fields_set and self.is_primary is None
        ):
            raise ValueError("Indica al menos un cambio válido.")
        return self


class StudentAcademicRecordRead(TimestampRead):
    id: UUID
    student_id: UUID
    study_plan_id: UUID
    admission_period_id: UUID | None
    current_cycle: int | None
    status: AcademicRecordStatus
    is_primary: bool
    started_at: date | None
    ended_at: date | None
    data_source: AcademicDataSource
    identification_method: PlanIdentificationMethod
    verification_status: AcademicVerificationStatus
    verified_at: datetime | None
