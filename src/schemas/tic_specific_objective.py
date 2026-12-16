from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import NonBlankText


class TicSpecificObjectiveRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    version_id: UUID
    position: int
    description: str
    methodology: str | None


class TicSpecificObjectiveCreate(BaseModel):
    """El orden se deriva de la posición en la lista de objetivos."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    description: NonBlankText
    methodology: NonBlankText | None = None
