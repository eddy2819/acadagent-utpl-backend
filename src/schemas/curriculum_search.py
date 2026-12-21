from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class CurriculumSearchItem(BaseModel):
    study_plan_id: UUID

    version: str

    program_code: str
    program_name: str

    delivery_mode: str | None

    course_id: UUID

    code: str
    name: str

    cycle: int | None

    credits: Decimal | None
    hours: Decimal | None

    curricular_group: str | None
    curricular_unit: str | None

    itinerary: int | None = None

    is_active: bool


class CurriculumSearchRead(BaseModel):
    query: str

    total: int
    offset: int
    limit: int

    items: list[CurriculumSearchItem] = Field(
        default_factory=list
    )
