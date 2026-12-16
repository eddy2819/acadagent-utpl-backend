from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import PositiveInteger


class ProposalSelectionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    execution_id: UUID
    proposal_version_id: UUID
    submission_id: UUID
    stage: str
    position: int
    process_type: str


class ProposalSelectionRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    execution_id: UUID
    proposal_version_id: UUID
    submission_id: UUID
    stage: Literal["summary", "extended"]
    position: PositiveInteger
    process_type: Literal["proposal_validation"]
