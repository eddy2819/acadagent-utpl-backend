from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class SearchResult(Base):
    __tablename__ = "search_results"
    __table_args__ = (
        ForeignKeyConstraint(
            ["retrieval_id", "index_profile_id"],
            ["retrievals.id", "retrievals.index_profile_id"],
            ondelete="RESTRICT",
            name="fk_search_results_retrieval_id_1",
        ),
        ForeignKeyConstraint(
            ["fragment_id", "index_profile_id"],
            ["fragment_indexings.fragment_id", "fragment_indexings.index_profile_id"],
            ondelete="RESTRICT",
            name="fk_search_results_fragment_id_2",
        ),
        UniqueConstraint(
            "retrieval_id", "position", name="uq_search_results_retrieval_id_3"
        ),
        UniqueConstraint(
            "retrieval_id", "fragment_id", name="uq_search_results_retrieval_id_4"
        ),
        UniqueConstraint("id", "fragment_id", name="uq_search_results_id_5"),
        CheckConstraint("position > 0", name="ck_search_results_position_6"),
        CheckConstraint(
            "score::text NOT IN ('NaN','Infinity','-Infinity')",
            name="ck_search_results_score_7",
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    retrieval_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    index_profile_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    fragment_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    position: Mapped[int] = mapped_column(Integer)
    score: Mapped[Decimal] = mapped_column(Numeric)
