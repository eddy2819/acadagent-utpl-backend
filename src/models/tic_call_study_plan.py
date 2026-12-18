from uuid import UUID

from sqlalchemy import ForeignKey, true
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from src.models.academic_base import Timestamps


class TicCallStudyPlan(Timestamps, Base):
    __tablename__ = "tic_call_study_plans"
    tic_call_id: Mapped[UUID] = mapped_column(
        ForeignKey("tic_calls.id", ondelete="RESTRICT"), primary_key=True
    )
    study_plan_id: Mapped[UUID] = mapped_column(
        ForeignKey("study_plans.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    is_active: Mapped[bool] = mapped_column(server_default=true())
