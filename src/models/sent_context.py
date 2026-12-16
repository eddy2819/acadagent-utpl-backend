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


class SentContext(Base):
    __tablename__ = "sent_contexts"
    __table_args__ = (
        UniqueConstraint(
            "model_call_id", "citation_alias", name="uq_sent_contexts_model_call_id_1"
        ),
        UniqueConstraint(
            "model_call_id", "position", name="uq_sent_contexts_model_call_id_2"
        ),
        ForeignKeyConstraint(
            ["search_result_id", "fragment_id"],
            ["search_results.id", "search_results.fragment_id"],
            ondelete="RESTRICT",
            name="fk_sent_contexts_search_result_id_3",
        ),
        UniqueConstraint("id", "fragment_id", name="uq_sent_contexts_id_4"),
        CheckConstraint(
            "citation_alias ~ '[^[:space:]]'", name="ck_sent_contexts_citation_alias_5"
        ),
        CheckConstraint("position > 0", name="ck_sent_contexts_position_6"),
        CheckConstraint(
            "transformation_version ~ '[^[:space:]]'",
            name="ck_sent_contexts_transformation_ver_7",
        ),
        CheckConstraint(
            "content_hmac ~ '^[0-9a-f]{64}$'", name="ck_sent_contexts_content_hmac_8"
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    model_call_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("model_calls.id", ondelete="RESTRICT")
    )
    search_result_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    citation_alias: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer)
    transformation_version: Mapped[str] = mapped_column(Text)
    content_hmac: Mapped[str] = mapped_column(Text)
    fragment_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
