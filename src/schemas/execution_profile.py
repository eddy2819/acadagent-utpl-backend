from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import NonBlankText, PositiveInteger


class ExecutionProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    execution_id: UUID
    agent_profile_id: UUID
    node: str
    priority: int


class ExecutionProfileRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    execution_id: UUID
    agent_profile_id: UUID
    node: NonBlankText
    priority: PositiveInteger
