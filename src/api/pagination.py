from typing import Annotated

from fastapi import Query

from src.core.constants import DEFAULT_LIMIT, DEFAULT_OFFSET, MAX_LIMIT

Offset = Annotated[int, Query(ge=DEFAULT_OFFSET)]
Limit = Annotated[int, Query(ge=1, le=MAX_LIMIT)]

__all__ = ["DEFAULT_LIMIT", "DEFAULT_OFFSET", "Limit", "Offset"]
