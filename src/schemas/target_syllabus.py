from datetime import date
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    JsonValue,
    model_validator,
)

StructuredContent = dict[str, JsonValue] | list[JsonValue]


class TargetSyllabusCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    study_plan_course_id: UUID
    document_version_id: UUID

    minimum_contents: StructuredContent
    learning_outcomes: StructuredContent | None = None
    hours_by_component: dict[str, JsonValue] | None = None
    competencies: StructuredContent | None = None

    valid_from: date
    valid_until: date | None = None

    @model_validator(mode="after")
    def validate_syllabus(self):
        if not self.minimum_contents:
            raise ValueError("minimum_contents must not be empty.")

        if self.valid_until is not None and self.valid_until < self.valid_from:
            raise ValueError("valid_until must be greater than or equal to valid_from.")

        return self


class TargetSyllabusRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    study_plan_course_id: UUID
    document_version_id: UUID

    minimum_contents: StructuredContent
    learning_outcomes: StructuredContent | None
    hours_by_component: dict[str, JsonValue] | None
    competencies: StructuredContent | None

    valid_from: date
    valid_until: date | None
