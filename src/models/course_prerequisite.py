from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class CoursePrerequisite(Base):
    __tablename__ = "course_prerequisites"
    __table_args__ = (
        ForeignKeyConstraint(
            ["course_id", "study_plan_id"],
            ["study_plan_courses.id", "study_plan_courses.study_plan_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["prerequisite_id", "study_plan_id"],
            ["study_plan_courses.id", "study_plan_courses.study_plan_id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "course_id <> prerequisite_id", name="ck_prerequisite_not_self"
        ),
        Index("ix_prerequisites_plan", "study_plan_id"),
    )
    course_id: Mapped[UUID] = mapped_column(primary_key=True)
    prerequisite_id: Mapped[UUID] = mapped_column(primary_key=True)
    study_plan_id: Mapped[UUID]
