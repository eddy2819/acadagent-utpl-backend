from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    model_validator,
)

from src.schemas.common import NonBlankText


class ExecutionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    submission_id: UUID
    rule_version_id: UUID
    previous_execution_id: UUID | None
    thread_id: str
    idempotency_key: str
    status: str
    workflow_version: str
    created_at: datetime
    finished_at: datetime | None
    stage: str
    process_type: str
    rubric_version_id: UUID | None


class ExecutionRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    submission_id: UUID
    rule_version_id: UUID
    previous_execution_id: UUID | None = None
    thread_id: NonBlankText
    idempotency_key: NonBlankText
    status: Literal["pending", "running", "waiting", "succeeded", "failed", "cancelled"]
    workflow_version: NonBlankText
    finished_at: AwareDatetime | None = None
    stage: NonBlankText
    process_type: Literal["proposal_validation", "course_equivalency"]
    rubric_version_id: UUID | None = None

    @model_validator(mode="after")
    def check_tic_rubric(self):
        if self.process_type == "proposal_validation" and (
            self.rubric_version_id is None or self.stage not in {"summary", "extended"}
        ):
            raise ValueError("La ejecución TIC requiere etapa y rúbrica.")
        return self
