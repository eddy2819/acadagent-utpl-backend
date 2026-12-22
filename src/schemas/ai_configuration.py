from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    field_validator,
)

from src.schemas.common import NonBlankText, PositiveInteger


class ProviderVerification(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    provider: Literal["google", "ollama"]
    model: NonBlankText
    checked_at: AwareDatetime
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    model_digest: NonBlankText | None = None


class AIConfigurationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    code: str
    version: int
    mode: str
    provider: str
    model: str
    model_version: str
    parameters: dict[str, JsonValue]
    timeout_ms: int
    max_retries: int
    published_at: datetime | None
    verification: ProviderVerification | None = None


class AIConfigurationRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    code: NonBlankText
    version: PositiveInteger
    mode: Literal["local", "cloud"]
    provider: NonBlankText
    model: NonBlankText
    model_version: NonBlankText
    parameters: dict[str, JsonValue]
    timeout_ms: PositiveInteger
    max_retries: Annotated[int, Field(strict=True, ge=0, le=2147483647)]
    published_at: AwareDatetime | None = None

    @field_validator("parameters")
    @classmethod
    def reject_secrets(cls, parameters):
        pending = [parameters]
        while pending:
            node = pending.pop()
            if isinstance(node, dict):
                if any(
                    key.lower().replace("-", "_")
                    in {
                        "api_key",
                        "apikey",
                        "password",
                        "secret",
                        "authorization",
                        "access_token",
                        "refresh_token",
                        "private_key",
                    }
                    for key in node
                ):
                    raise ValueError(
                        "Las credenciales se gestionan fuera de los parámetros."
                    )
                pending.extend(node.values())
            elif isinstance(node, list):
                pending.extend(node)
        return parameters
