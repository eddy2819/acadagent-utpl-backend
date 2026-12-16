from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, JsonValue


class TicContextRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    submission_id: UUID
    case_file_id: UUID
    tic_call_id: UUID
    profile_id: UUID | None
    academic_summary: dict[str, JsonValue] | None
    profile_missing: bool
    created_at: datetime
    stage: str
    student_id: UUID
    study_plan_id: UUID
    process_type: str


class TicContextCreate(BaseModel):
    """El servicio verifica la pertenencia del perfil a la convocatoria y al solicitante."""

    model_config = ConfigDict(extra="forbid")
    submission_id: UUID
    tic_call_id: UUID
    stage: Literal["summary", "extended"]
    profile_id: UUID | None = None
