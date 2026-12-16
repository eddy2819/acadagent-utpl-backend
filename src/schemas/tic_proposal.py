from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class TicProposalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    case_file_id: UUID
    tic_call_id: UUID
    created_at: datetime


class TicProposalCreate(BaseModel):
    """El solicitante y el correo se toman de la sesión autenticada."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    case_file_id: UUID
    tic_call_id: UUID
