from uuid import UUID

from pydantic import BaseModel, ConfigDict, model_validator

from src.schemas.common import NonBlankText, Sha256Hex


class TicEvidenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    evaluation_id: UUID
    criterion_id: UUID | None
    purpose: str
    source_id: UUID | None
    fragment_id: UUID | None
    field_path: str | None
    value_hash: str | None


class TicEvidenceRecord(BaseModel):
    """Entrada interna del servicio. No exponer como cuerpo público."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    evaluation_id: UUID
    criterion_id: UUID | None = None
    purpose: NonBlankText
    source_id: UUID | None = None
    fragment_id: UUID | None = None
    field_path: NonBlankText | None = None
    value_hash: Sha256Hex | None = None

    @model_validator(mode="after")
    def validate_source(self):
        if self.fragment_id is None:
            if (
                not self.field_path
                or not self.field_path.startswith("/")
                or not self.value_hash
                or self.source_id is not None
            ):
                raise ValueError("La evidencia de formulario requiere ruta y hash.")
        elif self.field_path is not None or self.value_hash is not None:
            raise ValueError("La evidencia documental utiliza solo el fragmento.")
        return self
