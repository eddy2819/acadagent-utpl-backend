from __future__ import annotations

from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

DocumentType = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=100,
        pattern=r"^[a-z][a-z0-9_]*$",
    ),
]

DocumentTitle = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=300,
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
