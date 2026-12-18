from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StrictBool, model_validator

from src.schemas.common import CatalogCode, DescriptionText, LongText


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class ReadModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class TimestampRead(ReadModel):
    created_at: datetime
    updated_at: datetime


class CatalogCreate(InputModel):
    code: CatalogCode
    name: LongText
    description: DescriptionText | None = None


class CatalogUpdate(InputModel):
    name: LongText | None = None
    description: DescriptionText | None = None
    is_active: StrictBool | None = None

    @model_validator(mode="after")
    def validate_patch(self) -> Self:
        if not self.model_fields_set or any(
            getattr(self, k) is None for k in self.model_fields_set - {"description"}
        ):
            raise ValueError("Envía cambios válidos. Solo la descripción admite nulo.")
        return self


class CatalogRead(TimestampRead):
    id: UUID
    code: str
    name: str
    description: str | None
    is_active: bool
