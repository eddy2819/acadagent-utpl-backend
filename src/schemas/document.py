from __future__ import annotations

from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

from src.core.constants import (
    DOCUMENT_TITLE_LENGTH,
    DOCUMENT_TYPE_LENGTH,
    DOCUMENT_TYPE_PATTERN,
)

DocumentType = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=DOCUMENT_TYPE_LENGTH,
        pattern=DOCUMENT_TYPE_PATTERN,
    ),
]

DocumentTitle = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=DOCUMENT_TITLE_LENGTH,
    ),
]


class DocumentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_file_id: UUID | None = None
    document_type: DocumentType
    title: DocumentTitle


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_file_id: UUID | None
    document_type: str
    title: str
