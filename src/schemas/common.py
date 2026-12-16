"""Tipos compartidos para campos con el mismo contrato de entrada."""

from typing import Annotated

from pydantic import (
    BeforeValidator,
    Field,
    StringConstraints,
)


def normalize_catalog_code(value: object) -> object:
    """Normaliza códigos institucionales y de catálogo."""

    if isinstance(value, str):
        return value.strip().upper()

    return value


NonBlankText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
    ),
]


ShortText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=50,
    ),
]


MediumText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=100,
    ),
]


LongText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=200,
    ),
]


QuestionText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=500,
    ),
]


DescriptionText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=1000,
    ),
]


CommentText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=2000,
    ),
]


PreliminaryIdeaText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=3000,
    ),
]


CatalogCode = Annotated[
    str,
    StringConstraints(
        min_length=1,
        max_length=50,
        pattern=r"^[A-Z0-9][A-Z0-9_-]*$",
    ),
    BeforeValidator(normalize_catalog_code),
]


PositiveInteger = Annotated[
    int,
    Field(
        strict=True,
        ge=1,
        le=2_147_483_647,
    ),
]


PositiveSmallInteger = Annotated[
    int,
    Field(
        strict=True,
        ge=1,
        le=32767,
    ),
]


Sha256Hex = Annotated[
    str,
    StringConstraints(
        min_length=64,
        max_length=64,
        pattern=r"^[0-9a-f]{64}$",
    ),
]
