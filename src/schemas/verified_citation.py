from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import NonBlankText


class VerifiedCitationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    sent_context_id: UUID
    claim_key: str
    verified_at: datetime
    evidence_id: UUID
    fragment_id: UUID


class VerifiedCitationRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    sent_context_id: UUID
    claim_key: NonBlankText
    evidence_id: UUID
    fragment_id: UUID
