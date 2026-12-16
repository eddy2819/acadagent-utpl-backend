from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import NonBlankText


class TicRelatedCourseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    evaluation_id: UUID
    course_id: UUID
    justification: str


class TicRelatedCourseRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    evaluation_id: UUID
    course_id: UUID
    justification: NonBlankText
