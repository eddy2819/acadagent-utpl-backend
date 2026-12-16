from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    StrictBool,
    field_validator,
)

from src.enums import TicProfileStatus
from src.schemas.common import NonBlankText, ShortText


class AcademicAnswersV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    academic_performance: (
        Literal[
            "outstanding",
            "very_good",
            "good",
            "regular",
            "deficient",
        ]
        | None
    ) = None

    has_project_experience: StrictBool | None = None

    software_experience: (
        Literal[
            "yes",
            "no",
            "interested_in_learning",
        ]
        | None
    ) = None

    programming_languages: list[ShortText] | None = None

    competency_areas: list[ShortText] | None = None

    technical_strengths: list[ShortText] | None = None

    teamwork_communication: (
        Literal[
            "very_good",
            "good",
            "regular",
            "poor",
        ]
        | None
    ) = None

    problem_solving: StrictBool | None = None

    tic_expectations: list[ShortText] | None = None

    preliminary_idea: NonBlankText | None = None

    time_availability: (
        Literal[
            "full_time",
            "part_time",
            "limited",
        ]
        | None
    ) = None

    has_required_resources: StrictBool | None = None

    has_project_location: StrictBool | None = None

    @field_validator(
        "programming_languages",
        "competency_areas",
        "technical_strengths",
        "tic_expectations",
    )
    @classmethod
    def validate_unique_values(cls, values):
        if values is not None:
            if len(values) != len(set(values)):
                raise ValueError("No se permiten opciones duplicadas.")

        return values


class TicAcademicProfileCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tic_call_id: UUID
    study_plan_id: UUID


class TicAcademicProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    academic_answers: AcademicAnswersV1


class TicAcademicProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    student_id: UUID
    tic_call_id: UUID
    survey_version_id: UUID
    study_plan_id: UUID
    version_number: int
    status: TicProfileStatus
    academic_answers: AcademicAnswersV1
    submitted_at: datetime | None
    created_at: datetime
    updated_at: datetime
