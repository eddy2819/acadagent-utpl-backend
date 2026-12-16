from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, Integer, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class IndexProfile(Base):
    __tablename__ = "index_profiles"
    __table_args__ = (
        UniqueConstraint(
            "physical_collection", name="uq_index_profiles_physical_collectio_1"
        ),
        CheckConstraint(
            "status IN ('pending','active','retired')",
            name="ck_index_profiles_status_2",
        ),
        CheckConstraint(
            "logical_collection ~ '[^[:space:]]'",
            name="ck_index_profiles_logical_collection_3",
        ),
        CheckConstraint(
            "physical_collection ~ '[^[:space:]]'",
            name="ck_index_profiles_physical_collectio_4",
        ),
        CheckConstraint(
            "embedding_provider ~ '[^[:space:]]'",
            name="ck_index_profiles_embedding_provider_5",
        ),
        CheckConstraint(
            "embedding_model ~ '[^[:space:]]'",
            name="ck_index_profiles_embedding_model_6",
        ),
        CheckConstraint(
            "embedding_version ~ '[^[:space:]]'",
            name="ck_index_profiles_embedding_version_7",
        ),
        CheckConstraint("dimension > 0", name="ck_index_profiles_dimension_8"),
        CheckConstraint(
            "preprocessing_version ~ '[^[:space:]]'",
            name="ck_index_profiles_preprocessing_vers_9",
        ),
        CheckConstraint("status ~ '[^[:space:]]'", name="ck_index_profiles_status_10"),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    logical_collection: Mapped[str] = mapped_column(Text)
    physical_collection: Mapped[str] = mapped_column(Text)
    embedding_provider: Mapped[str] = mapped_column(Text)
    embedding_model: Mapped[str] = mapped_column(Text)
    embedding_version: Mapped[str] = mapped_column(Text)
    dimension: Mapped[int] = mapped_column(Integer)
    preprocessing_version: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
