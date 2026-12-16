from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class TicProposalComponent(Base):
    __tablename__ = "tic_proposal_components"
    __table_args__ = (
        ForeignKeyConstraint(
            ["objective_id", "version_id"],
            ["tic_specific_objectives.id", "tic_specific_objectives.version_id"],
            ondelete="RESTRICT",
            name="fk_tic_proposal_components_objective_id_1",
        ),
        UniqueConstraint(
            "version_id", "position", name="uq_tic_proposal_components_version_id_2"
        ),
        CheckConstraint(
            "estimated_hours > 0", name="ck_tic_proposal_components_estimated_hours_3"
        ),
        CheckConstraint("position > 0", name="ck_tic_proposal_components_position_4"),
        CheckConstraint(
            "description ~ '[^[:space:]]'",
            name="ck_tic_proposal_components_description_5",
        ),
        CheckConstraint(
            "estimated_hours::text NOT IN ('NaN','Infinity','-Infinity')",
            name="ck_tic_proposal_components_estimated_hours_6",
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
    estimated_hours: Mapped[Decimal | None] = mapped_column(Numeric)
