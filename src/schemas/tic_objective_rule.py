from uuid import UUID

from pydantic import BaseModel, ConfigDict, JsonValue

from src.schemas.common import NonBlankText


class TicObjectiveRuleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    rule_version_id: UUID
    code: str
    predicate_version: str
    parameters: dict[str, JsonValue]
    legal_basis: str | None


class TicObjectiveRuleRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    rule_version_id: UUID
    code: NonBlankText
    predicate_version: NonBlankText
    parameters: dict[str, JsonValue]
    legal_basis: NonBlankText | None = None
