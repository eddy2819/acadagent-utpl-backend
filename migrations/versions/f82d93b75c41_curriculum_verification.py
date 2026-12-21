"""Add curriculum verification and institutional traceability."""

from alembic import op
import sqlalchemy as sa

from sqlalchemy.dialects import postgresql


revision = "f82d93b75c41"
down_revision = "e71c82a64b30"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "curriculum_reviews",

        sa.Column(
            "id",
            sa.Uuid(),
            primary_key=True,
        ),

        sa.Column(
            "study_plan_id",
            sa.Uuid(),
            sa.ForeignKey(
                "study_plans.id",
                ondelete="RESTRICT",
            ),
            nullable=False,
        ),

        sa.Column(
            "academic_source_id",
            sa.Uuid(),
            sa.ForeignKey(
                "academic_sources.id",
                ondelete="RESTRICT",
            ),
            nullable=True,
        ),

        sa.Column(
            "status",
            sa.String(30),
            nullable=False,
        ),

        sa.Column(
            "available_for_reference",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),

        sa.Column(
            "content_sha256",
            sa.String(64),
            nullable=False,
        ),

        sa.Column(
            "curriculum_snapshot",
            postgresql.JSONB(),
            nullable=False,
        ),

        sa.Column(
            "reviewed_by",
            sa.Uuid(),
            sa.ForeignKey(
                "users.id",
                ondelete="RESTRICT",
            ),
            nullable=False,
        ),

        sa.Column(
            "reviewed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),

        sa.Column(
            "observations",
            sa.Text(),
            nullable=True,
        ),

        sa.Column(
            "revision_number",
            sa.Integer(),
            nullable=False,
        ),

        sa.UniqueConstraint(
            "study_plan_id",
            "revision_number",
            name="uq_curriculum_review_revision",
        ),

        sa.CheckConstraint(
            "status IN ('reference', 'verified', 'rejected')",
            name="ck_curriculum_review_status",
        ),

        sa.CheckConstraint(
            "revision_number > 0",
            name="ck_curriculum_review_revision",
        ),

        sa.CheckConstraint(
            "content_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_curriculum_review_hash",
        ),

        sa.CheckConstraint(
            "status <> 'verified' OR academic_source_id IS NOT NULL",
            name="ck_curriculum_verified_source",
        ),

        sa.CheckConstraint(
            "status <> 'rejected' OR NOT available_for_reference",
            name="ck_curriculum_rejected_reference",
        ),

        sa.CheckConstraint(
            "jsonb_typeof(curriculum_snapshot) = 'object'",
            name="ck_curriculum_review_snapshot",
        ),
    )

    op.create_index(
        "ix_curriculum_reviews_plan_date",
        "curriculum_reviews",
        ["study_plan_id", "reviewed_at"],
    )

    op.create_index(
        "ix_curriculum_reviews_source",
        "curriculum_reviews",
        ["academic_source_id"],
    )

    op.create_index(
        "ix_curriculum_reviews_reviewer",
        "curriculum_reviews",
        ["reviewed_by"],
    )

    op.execute("""
        CREATE FUNCTION prevent_curriculum_review_changes()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            RAISE EXCEPTION
                'Las revisiones curriculares son inmutables';
        END;
        $$;
    """)

    op.execute("""
        CREATE TRIGGER trg_curriculum_reviews_immutable

        BEFORE UPDATE OR DELETE
        ON curriculum_reviews

        FOR EACH ROW

        EXECUTE FUNCTION prevent_curriculum_review_changes();
    """)


def downgrade() -> None:
    op.execute("""
        DROP TRIGGER IF EXISTS
            trg_curriculum_reviews_immutable
        ON curriculum_reviews
    """)

    op.execute("""
        DROP FUNCTION IF EXISTS
            prevent_curriculum_review_changes()
    """)

    op.drop_index(
        "ix_curriculum_reviews_reviewer",
        table_name="curriculum_reviews",
    )

    op.drop_index(
        "ix_curriculum_reviews_source",
        table_name="curriculum_reviews",
    )

    op.drop_index(
        "ix_curriculum_reviews_plan_date",
        table_name="curriculum_reviews",
    )

    op.drop_table("curriculum_reviews")
