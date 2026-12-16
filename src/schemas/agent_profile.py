from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import NonBlankText, PositiveInteger


class AgentProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    agent: str
    node: str
    workflow_version: str
    version: int
    token_limit: int
    configuration_id: UUID
    template_id: UUID


class AgentProfileRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    agent: NonBlankText
    node: NonBlankText
    workflow_version: NonBlankText
    version: PositiveInteger
    token_limit: PositiveInteger
    configuration_id: UUID
    template_id: UUID
