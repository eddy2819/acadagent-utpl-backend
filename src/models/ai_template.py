from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, Integer, Text, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class AITemplate(Base):
    __tablename__ = "ai_templates"
    __table_args__ = (
        UniqueConstraint("code", "version", name="uq_ai_templates_code_1"),
        CheckConstraint("code ~ '[^[:space:]]'", name="ck_ai_templates_code_2"),
        CheckConstraint("version > 0", name="ck_ai_templates_version_3"),
        CheckConstraint("git_path ~ '[^[:space:]]'", name="ck_ai_templates_git_path_4"),
        CheckConstraint(
            "git_commit ~ '[^[:space:]]'", name="ck_ai_templates_git_commit_5"
        ),
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="ck_ai_templates_sha256_6"),
        CheckConstraint(
            "jsonb_typeof(input_schema) = 'object'",
            name="ck_ai_templates_jsonb_typeof_7",
        ),
        CheckConstraint(
            "jsonb_typeof(output_schema) = 'object'",
            name="ck_ai_templates_jsonb_typeof_8",
        ),
    )
    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid4
    )
    code: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer)
    git_path: Mapped[str] = mapped_column(Text)
    git_commit: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(Text)
    input_schema: Mapped[dict] = mapped_column(JSONB(none_as_null=True))
    output_schema: Mapped[dict] = mapped_column(JSONB(none_as_null=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
