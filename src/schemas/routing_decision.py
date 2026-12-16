from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StrictBool, model_validator

from src.schemas.common import NonBlankText, PositiveInteger


class RoutingDecisionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    step_id: UUID
    agent_profile_id: UUID
    policy_id: UUID
    attempt: int
    destination: str
    decision: str
    reason_code: str
    anonymized: bool
    decided_at: datetime
    execution_id: UUID
    node: str


class RoutingDecisionRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    step_id: UUID
    agent_profile_id: UUID
    policy_id: UUID
    attempt: PositiveInteger
    destination: Literal["local", "cloud"]
    decision: Literal["allow", "block"]
    reason_code: NonBlankText
    anonymized: StrictBool
    execution_id: UUID
    node: NonBlankText

    @model_validator(mode="after")
    def require_anonymization(self):
        if (
            self.destination == "cloud"
            and self.decision == "allow"
            and not self.anonymized
        ):
            raise ValueError("La nube requiere anonimización previa.")
        return self
