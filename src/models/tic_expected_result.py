from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class TicExpectedResult(Base):
    __tablename__ = "tic_expected_results"
    __table_args__ = (
        ForeignKeyConstraint(
            ["objective_id", "version_id"],
            ["tic_specific_objectives.id", "tic_specific_objectives.version_id"],
            ondelete="RESTRICT",
            name="fk_tic_expected_results_objective_id_1",
        ),
        UniqueConstraint(
            "version_id", "position", name="uq_tic_expected_results_version_id_2"
        ),
        CheckConstraint("position > 0", name="ck_tic_expected_results_position_3"),
        CheckConstraint(
            "description ~ '[^[:space:]]'", name="ck_tic_expected_results_description_4"
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    version_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tic_proposal_versions.id", ondelete="RESTRICT")
    )
    objective_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    position: Mapped[int] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(Text)
