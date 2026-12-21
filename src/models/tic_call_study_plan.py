from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Integer, false, true
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from src.models.academic_base import Timestamps


class TicCallStudyPlan(Timestamps, Base):
    __tablename__ = "tic_call_study_plans"
    __table_args__ = (
        CheckConstraint(
            "required_proposals BETWEEN 1 AND 2", name="ck_call_plan_proposals"
        ),
    )
    tic_call_id: Mapped[UUID] = mapped_column(
        ForeignKey("tic_calls.id", ondelete="RESTRICT"), primary_key=True
    )
    study_plan_id: Mapped[UUID] = mapped_column(
        ForeignKey("study_plans.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    is_active: Mapped[bool] = mapped_column(server_default=true())
    survey_version_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("tic_survey_versions.id", ondelete="RESTRICT")
    )
    rubric_version_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("rubric_versions.id", ondelete="RESTRICT")
    )
    rule_version_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("rule_versions.id", ondelete="RESTRICT")
    )
    extended_rubric_version_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("rubric_versions.id", ondelete="RESTRICT")
    )
    required_proposals: Mapped[int] = mapped_column(Integer, server_default="2")
    profile_required: Mapped[bool] = mapped_column(server_default=false())
