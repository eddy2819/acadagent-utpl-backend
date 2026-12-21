from datetime import datetime
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    field_validator,
    model_validator,
)

from src.enums import (
    CurriculumReviewStatus,
    CurriculumVerificationState,
)


class AcademicSourceCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    origin: str = Field(
        min_length=2,
        max_length=100,
    )

    institutional_reference: str = Field(
        min_length=5,
        max_length=2000,
    )

    document_version_id: UUID | None = None

    valid_until: AwareDatetime | None = None


class CurriculumReviewCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    status: CurriculumReviewStatus

    academic_source_id: UUID | None = None

    available_for_reference: StrictBool = False

    expected_content_sha256: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )

    observations: str | None = Field(
        default=None,
        max_length=3000,
    )

    @field_validator("observations")
    @classmethod
    def normalize_observations(
        cls,
        value: str | None,
    ) -> str | None:
        return value or None

    @model_validator(mode="after")
    def validate_review(self):
        if (
            self.status == CurriculumReviewStatus.VERIFIED
            and self.academic_source_id is None
        ):
            raise ValueError(
                "Una verificación requiere una fuente académica."
            )

        if (
            self.status == CurriculumReviewStatus.REJECTED
            and self.available_for_reference
        ):
            raise ValueError(
                "Una malla rechazada no puede utilizarse "
                "como referencia."
            )

        if (
            self.status == CurriculumReviewStatus.REJECTED
            and not self.observations
        ):
            raise ValueError(
                "Debes justificar el rechazo."
            )

        return self


class CurriculumReviewRead(BaseModel):
    model_config = ConfigDict(
        from_attributes=True
    )

    id: UUID

    study_plan_id: UUID

    academic_source_id: UUID | None

    revision_number: int

    status: CurriculumReviewStatus

    available_for_reference: bool

    content_sha256: str

    reviewed_by: UUID
    reviewed_at: datetime

    observations: str | None


class CurriculumVerificationRead(BaseModel):
    study_plan_id: UUID

    version: str

    verification_status: CurriculumVerificationState

    available_for_reference: bool

    content_sha256: str

    review_id: UUID | None = None

    revision_number: int | None = None

    academic_source_id: UUID | None = None

    reviewed_at: datetime | None = None

    source_valid_until: datetime | None = None

    limitations: list[str] = Field(
        default_factory=list
    )


class CurriculumReviewHistoryRead(BaseModel):
    study_plan_id: UUID

    total: int
    offset: int
    limit: int

    items: list[CurriculumReviewRead] = Field(
        default_factory=list
    )
