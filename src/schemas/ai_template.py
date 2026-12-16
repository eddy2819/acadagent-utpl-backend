from datetime import datetime
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, JsonValue

from src.schemas.common import NonBlankText, PositiveInteger, Sha256Hex


class AITemplateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    code: str
    version: int
    git_path: str
    git_commit: str
    sha256: str
    input_schema: dict[str, JsonValue]
    output_schema: dict[str, JsonValue]
    published_at: datetime | None


class AITemplateRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    code: NonBlankText
    version: PositiveInteger
    git_path: NonBlankText
    git_commit: NonBlankText
    sha256: Sha256Hex
    input_schema: dict[str, JsonValue]
    output_schema: dict[str, JsonValue]
    published_at: AwareDatetime | None = None
