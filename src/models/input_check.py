from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class InputCheck(Base):
    __tablename__ = "input_checks"
    __table_args__ = (
        UniqueConstraint(
            "routing_decision_id",
            "control",
            name="uq_input_checks_routing_decision_i_1",
        ),
        CheckConstraint("control ~ '[^[:space:]]'", name="ck_input_checks_control_2"),
        CheckConstraint("result ~ '[^[:space:]]'", name="ck_input_checks_result_3"),
        CheckConstraint("quantity >= 0", name="ck_input_checks_quantity_4"),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    routing_decision_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("routing_decisions.id", ondelete="RESTRICT")
    )
    control: Mapped[str] = mapped_column(Text)
    result: Mapped[str] = mapped_column(Text)
    quantity: Mapped[int | None] = mapped_column(Integer)
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
