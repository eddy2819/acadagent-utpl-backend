"""AI prompt template management schemas."""

from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
)


class AITemplateCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    code: str = Field(
        min_length=2,
        max_length=100,
        pattern=r"^[A-Z][A-Z0-9_]+$",
    )

    git_path: str = Field(
        min_length=1,
        max_length=500,
    )

    git_commit: str = Field(
        pattern=r"^[0-9a-f]{40}([0-9a-f]{24})?$"
    )

    input_schema: dict[str, JsonValue]

    output_schema: dict[str, JsonValue]


class AIResolvedTemplate(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    id: UUID

    code: str

    version: int

    git_commit: str

    sha256: str

    content: str = Field(repr=False)

    input_schema: dict[str, JsonValue]

    output_schema: dict[str, JsonValue]
