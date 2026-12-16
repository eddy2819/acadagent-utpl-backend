from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, JsonValue, model_validator

from src.schemas.common import NonBlankText


class TicResolutionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    evaluation_id: UUID
    origin: str
    scope: str
    review_id: UUID | None
    objective_rule_id: UUID | None
    verification: dict[str, JsonValue] | None
    previous_id: UUID | None
    result: str
    reason: str
    decided_at: datetime


class TicResolutionRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    evaluation_id: UUID
    origin: Literal["human", "automatic"]
    scope: Literal["internal", "final"]
    review_id: UUID | None = None
    objective_rule_id: UUID | None = None
    verification: dict[str, JsonValue] | None = None
    previous_id: UUID | None = None
    result: NonBlankText
    reason: NonBlankText

    @model_validator(mode="after")
    def validate_authority(self):
        if self.origin == "human":
            if self.review_id is None or self.objective_rule_id is not None:
                raise ValueError("La resolución humana requiere una revisión.")
        elif (
            self.scope != "internal"
            or self.result != "rejected"
            or self.review_id is not None
            or self.objective_rule_id is None
            or not self.verification
        ):
            raise ValueError("Solo se admite rechazo interno con regla y comprobación.")
        return self
