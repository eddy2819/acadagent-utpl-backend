from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import NonBlankText, PositiveInteger


class ExecutionStepRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    execution_id: UUID
    node: str
    node_instance: str
    agent: str
    attempt: int
    status: str
    error_code: str | None
    checkpoint_ref: str | None
    created_at: datetime


class ExecutionStepRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    execution_id: UUID
    node: NonBlankText
    node_instance: NonBlankText
    agent: Literal["orchestrator", "course_equivalency", "proposal_validation"]
    attempt: PositiveInteger
    status: NonBlankText
    error_code: NonBlankText | None = None
    checkpoint_ref: NonBlankText | None = None
