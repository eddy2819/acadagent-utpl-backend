from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.enums import CourseDomainSource


class CourseDomainCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    course_id: UUID
    domain_id: UUID


class CourseDomainRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    course_id: UUID
    domain_id: UUID
    source: CourseDomainSource
    verified_at: datetime | None
    created_at: datetime
