from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class TicSpecificObjective(Base):
    __tablename__ = "tic_specific_objectives"
    __table_args__ = (
        UniqueConstraint(
            "version_id", "position", name="uq_tic_specific_objectives_version_id_1"
        ),
        UniqueConstraint("id", "version_id", name="uq_tic_specific_objectives_id_2"),
        CheckConstraint("position > 0", name="ck_tic_specific_objectives_position_3"),
        CheckConstraint(
            "description ~ '[^[:space:]]'",
            name="ck_tic_specific_objectives_description_4",
        ),
        CheckConstraint(
            "methodology ~ '[^[:space:]]'",
            name="ck_tic_specific_objectives_methodology_5",
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    version_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tic_proposal_versions.id", ondelete="RESTRICT")
    )
    position: Mapped[int] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(Text)
    methodology: Mapped[str | None] = mapped_column(Text)
