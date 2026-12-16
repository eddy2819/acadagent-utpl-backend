from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class FragmentIndexing(Base):
    __tablename__ = "fragment_indexings"
    __table_args__ = (
        UniqueConstraint(
            "index_profile_id",
            "chroma_id",
            name="uq_fragment_indexings_index_profile_id_1",
        ),
        CheckConstraint(
            "status IN ('pending','indexed','failed')",
            name="ck_fragment_indexings_status_2",
        ),
        CheckConstraint(
            "status <> 'indexed' OR (indexed_at IS NOT NULL AND indexed_text_hash IS NOT NULL AND error_code IS NULL)",
            name="ck_fragment_indexings_status_3",
        ),
        CheckConstraint(
            "status <> 'failed' OR error_code IS NOT NULL",
            name="ck_fragment_indexings_status_4",
        ),
        CheckConstraint(
            "chroma_id ~ '[^[:space:]]'", name="ck_fragment_indexings_chroma_id_5"
        ),
        CheckConstraint(
            "indexed_text_hash ~ '^[0-9a-f]{64}$'",
            name="ck_fragment_indexings_indexed_text_hash_6",
        ),
        CheckConstraint(
            "status ~ '[^[:space:]]'", name="ck_fragment_indexings_status_7"
        ),
        CheckConstraint(
            "error_code ~ '[^[:space:]]'", name="ck_fragment_indexings_error_code_8"
        ),
    )
    fragment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("source_fragments.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    index_profile_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("index_profiles.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    chroma_id: Mapped[str] = mapped_column(Text)
    indexed_text_hash: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    indexed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_code: Mapped[str | None] = mapped_column(Text)
