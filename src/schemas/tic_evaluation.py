from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.schemas.common import NonBlankText, PositiveInteger


class TicEvaluationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    execution_id: UUID
    proposal_version_id: UUID
    rubric_version_id: UUID
    affinity_source: str
    student_affinity: int | None
    traffic_light: str | None
    proposed_result: str | None
    limitations: str | None
    rubric_score: Decimal | None
    completeness: str
    created_at: datetime


class TicEvaluationRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    execution_id: UUID
    proposal_version_id: UUID
    rubric_version_id: UUID
    affinity_source: Literal["no_data", "profile", "academic_record", "mixed"]
    student_affinity: PositiveInteger | None = None
    traffic_light: NonBlankText | None = None
    proposed_result: NonBlankText | None = None
    limitations: NonBlankText | None = None
    rubric_score: Annotated[Decimal, Field(allow_inf_nan=False)] | None = None
    completeness: Literal["pending", "complete"]

    @model_validator(mode="after")
    def check_evaluation(self):
        if (self.affinity_source == "no_data") != (self.student_affinity is None):
            raise ValueError("La afinidad requiere una fuente.")
        if self.student_affinity is not None and self.student_affinity > 5:
            raise ValueError("La afinidad debe estar entre 1 y 5.")
        if self.completeness == "pending" and self.rubric_score is not None:
            raise ValueError("Una evaluación pendiente no tiene nota definitiva.")
        return self
