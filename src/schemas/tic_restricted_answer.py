from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.schemas.common import (
    CommentText,
    LongText,
)


class TicRestrictedAnswerCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        hide_input_in_errors=True,
    )

    gender: (
        Literal[
            "female",
            "male",
        ]
        | None
    ) = None

    residence: LongText | None = None

    project_location: LongText | None = None

    additional_comments: CommentText | None = None


class TicRestrictedAnswerMetadata(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    profile_id: UUID
    created_at: datetime
    updated_at: datetime
