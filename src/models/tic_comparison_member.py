from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class TicComparisonMember(Base):
    __tablename__ = "tic_comparison_members"
    __table_args__ = (
        ForeignKeyConstraint(
            ["evaluation_id", "execution_id"],
            ["tic_evaluations.id", "tic_evaluations.execution_id"],
            ondelete="RESTRICT",
            name="fk_tic_comparison_members_evaluation_id_1",
        ),
        UniqueConstraint(
            "execution_id", "position", name="uq_tic_comparison_members_execution_id_2"
        ),
        Index(
            "uq_tic_comparison_members_execution_id_3",
            "execution_id",
            unique=True,
            postgresql_where=text("recommended"),
        ),
        CheckConstraint("position > 0", name="ck_tic_comparison_members_position_4"),
    )
    execution_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tic_comparisons.execution_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    evaluation_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    position: Mapped[int] = mapped_column(Integer)
    recommended: Mapped[bool] = mapped_column(Boolean)
