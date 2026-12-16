from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class OutputValidation(Base):
    __tablename__ = "output_validations"
    __table_args__ = (
        UniqueConstraint(
            "model_call_id",
            "control",
            "version",
            name="uq_output_validations_model_call_id_1",
        ),
        CheckConstraint(
            "control ~ '[^[:space:]]'", name="ck_output_validations_control_2"
        ),
        CheckConstraint(
            "version ~ '[^[:space:]]'", name="ck_output_validations_version_3"
        ),
        CheckConstraint(
            "result ~ '[^[:space:]]'", name="ck_output_validations_result_4"
        ),
        CheckConstraint(
            "error_code ~ '[^[:space:]]'", name="ck_output_validations_error_code_5"
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    model_call_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("model_calls.id", ondelete="RESTRICT")
    )
    control: Mapped[str] = mapped_column(Text)
    version: Mapped[str] = mapped_column(Text)
    result: Mapped[str] = mapped_column(Text)
    error_code: Mapped[str | None] = mapped_column(Text)
    validated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
