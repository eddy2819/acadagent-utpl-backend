"""Persist semantic review metadata without academic text."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "b72a901e4c32"
down_revision = "a91c72de4601"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_privacy_reviews",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "policy_id", sa.Uuid(), sa.ForeignKey("ai_policies.id"), nullable=False
        ),
        sa.Column("fingerprint", sa.String(), nullable=False),
        sa.Column("detector", sa.String(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("categories", JSONB(), nullable=False),
        sa.Column("requester_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("reviewer_id", sa.Uuid(), sa.ForeignKey("users.id")),
        sa.Column("scanned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("policy_id", "fingerprint", name="uq_privacy_content"),
        sa.CheckConstraint(
            "status IN ('blocked','pending','approved','rejected','revoked')",
            name="ck_privacy_state",
        ),
        sa.CheckConstraint(
            "status != 'approved' OR (reviewer_id IS NOT NULL AND decided_at IS NOT NULL AND categories = '[]'::jsonb)",
            name="ck_privacy_approval",
        ),
    )


def downgrade() -> None:
    op.drop_table("ai_privacy_reviews")
