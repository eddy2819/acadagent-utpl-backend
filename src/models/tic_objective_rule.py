from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, ForeignKey, Text, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class TicObjectiveRule(Base):
    __tablename__ = "tic_objective_rules"
    __table_args__ = (
        UniqueConstraint(
            "rule_version_id", "code", name="uq_tic_objective_rules_rule_version_id_1"
        ),
        CheckConstraint("code ~ '[^[:space:]]'", name="ck_tic_objective_rules_code_2"),
        CheckConstraint(
            "predicate_version ~ '[^[:space:]]'",
            name="ck_tic_objective_rules_predicate_version_3",
        ),
        CheckConstraint(
            "jsonb_typeof(parameters) = 'object'",
            name="ck_tic_objective_rules_jsonb_typeof_4",
        ),
        CheckConstraint(
            "legal_basis ~ '[^[:space:]]'", name="ck_tic_objective_rules_legal_basis_5"
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    rule_version_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("rule_versions.id", ondelete="RESTRICT")
    )
    code: Mapped[str] = mapped_column(Text)
    predicate_version: Mapped[str] = mapped_column(Text)
    parameters: Mapped[dict] = mapped_column(JSONB(none_as_null=True))
    legal_basis: Mapped[str | None] = mapped_column(Text)
