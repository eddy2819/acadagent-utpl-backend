from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class TicRelatedCourse(Base):
    __tablename__ = "tic_related_courses"
    __table_args__ = (
        CheckConstraint(
            "justification ~ '[^[:space:]]'",
            name="ck_tic_related_courses_justification_2",
        ),
    )
    evaluation_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tic_evaluations.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    course_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("study_plan_courses.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    justification: Mapped[str] = mapped_column(Text)
