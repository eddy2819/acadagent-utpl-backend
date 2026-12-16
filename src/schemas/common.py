"""Tipos compartidos para campos que tienen el mismo contrato de entrada."""

from typing import Annotated

from pydantic import Field, StringConstraints

NonBlankText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
ShortText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
]
MediumText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
LongText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
PositiveInteger = Annotated[int, Field(strict=True, ge=1, le=2_147_483_647)]
PositiveSmallInteger = Annotated[int, Field(strict=True, ge=1, le=32767)]
Sha256Hex = Annotated[
    str, StringConstraints(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")
]
