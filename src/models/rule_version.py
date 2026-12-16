from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, Integer, Text, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class RuleVersion(Base):
    __tablename__ = "rule_versions"
    __table_args__ = (
        UniqueConstraint(
            "process_type", "version", name="uq_rule_versions_process_type_1"
        ),
        UniqueConstraint("id", "process_type", name="uq_rule_versions_id_2"),
        CheckConstraint(
            "process_type IN ('course_equivalency','proposal_validation')",
            name="ck_rule_versions_process_type_3",
        ),
        CheckConstraint("version > 0", name="ck_rule_versions_version_4"),
        CheckConstraint(
            "jsonb_typeof(parameters) = 'object'",
            name="ck_rule_versions_jsonb_typeof_5",
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    process_type: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer)
    parameters: Mapped[dict] = mapped_column(JSONB(none_as_null=True))
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
