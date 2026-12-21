from uuid import UUID

from pydantic import Field

from src.schemas.academic_base import InputModel
from src.schemas.common import ShortText


class PrerequisiteInput(InputModel):
    course_id: UUID
    prerequisite_id: UUID


class AcademicRequirements(InputModel):
    graduation_language_requirement: ShortText | None = None
    prerequisites: list[PrerequisiteInput] = Field(default_factory=list)


class AcademicRequirementsSeed(AcademicRequirements):
    study_plan_id: UUID
