"""Institutional syllabus workflow contracts."""

from datetime import date, datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    model_validator,
)

from src.schemas.syllabus_extraction import AcademicFact


class WorkflowContract(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        hide_input_in_errors=True,
        str_strip_whitespace=True,
    )


class InstitutionalUploadRead(WorkflowContract):
    document_id: UUID

    document_version_id: UUID

    academic_source_id: UUID

    version_number: int

    sha256: str

    size_bytes: int


class SyllabusDraftCreate(WorkflowContract):
    academic_source_id: UUID

    study_plan_id: UUID

    study_plan_course_id: UUID


class SyllabusDraftCorrection(WorkflowContract):
    expected_revision: int = Field(
        ge=1
    )

    facts: list[AcademicFact] = Field(
        min_length=1,
        max_length=2000,
        repr=False,
    )

    observation: str = Field(
        min_length=5,
        max_length=2000,
    )


class SyllabusDraftApproval(WorkflowContract):
    expected_revision: int = Field(
        ge=1
    )

    valid_from: date

    valid_until: date | None = None

    reviewed: StrictBool

    observation: str = Field(
        min_length=5,
        max_length=2000,
    )

    @model_validator(mode="after")
    def validate_approval(self) -> Self:
        if not self.reviewed:
            raise ValueError(
                "Se requiere la revisión institucional."
            )

        if (
            self.valid_until is not None
            and self.valid_until < self.valid_from
        ):
            raise ValueError(
                "El período de vigencia es inválido."
            )

        return self


class SyllabusDraftRejection(WorkflowContract):
    expected_revision: int = Field(
        ge=1
    )

    observation: str = Field(
        min_length=5,
        max_length=2000,
    )


class SyllabusDraftRead(BaseModel):
    model_config = ConfigDict(
        from_attributes=True
    )

    id: UUID

    study_plan_course_id: UUID

    academic_source_id: UUID

    document_version_id: UUID

    document_sha256: str

    status: Literal[
        "pending_review",
        "corrected",
        "approved",
        "rejected",
    ]

    revision: int

    facts: list[AcademicFact]

    extraction_metadata: dict

    created_by: UUID

    reviewed_by: UUID | None

    created_at: datetime

    reviewed_at: datetime | None

    target_syllabus_id: UUID | None


class SyllabusRevisionRead(BaseModel):
    model_config = ConfigDict(
        from_attributes=True
    )

    id: UUID

    draft_id: UUID

    revision: int

    action: str

    facts: list[AcademicFact]

    observation: str | None

    actor_id: UUID

    created_at: datetime


class SyllabusBulkItem(WorkflowContract):
    position: int

    status: Literal[
        "uploaded",
        "failed",
    ]

    result: InstitutionalUploadRead | None = None

    error_code: str | None = None


class SyllabusBulkResult(WorkflowContract):
    total: int

    uploaded: int

    failed: int

    items: list[SyllabusBulkItem]
