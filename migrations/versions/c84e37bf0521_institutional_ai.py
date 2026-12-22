"""Enforce AI roles and pin embedding configurations per execution."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "c84e37bf0521"
down_revision = "b72a901e4c32"
branch_labels = None
depends_on = None

CONSTRAINTS = {
    "ck_ai_role_provider": "(code IN ('DOCUMENT_EXTRACTION','EMBEDDINGS') AND provider='ollama' AND mode='local') OR (code IN ('ORCHESTRATOR','ORCHESTRATOR_REVIEW','ORCHESTRATOR_FINAL_REVIEW','HOMOLOGATION','TIC_VALIDATION') AND provider='google' AND mode='cloud')",
    "ck_ai_runtime_limits": "timeout_ms BETWEEN 1000 AND 600000 AND max_retries BETWEEN 0 AND 10",
    "ck_ai_role_parameters": "CASE WHEN code='EMBEDDINGS' THEN parameters ? 'batch_size' AND jsonb_typeof(parameters->'batch_size')='number' AND NOT parameters ? 'max_output_tokens' ELSE parameters ? 'max_output_tokens' AND jsonb_typeof(parameters->'max_output_tokens')='number' AND NOT parameters ? 'batch_size' AND COALESCE(parameters->'structured_output','true'::jsonb)='true'::jsonb END",
    "ck_ai_verification": "verification IS NULL OR (published_at IS NOT NULL AND jsonb_typeof(verification)='object' AND verification ? 'checked_at' AND verification ? 'fingerprint')",
}


def upgrade() -> None:
    op.add_column(
        "ai_configurations", sa.Column("verification", JSONB(), nullable=True)
    )
    for name, condition in CONSTRAINTS.items():
        op.create_check_constraint(name, "ai_configurations", condition)
    op.create_table(
        "execution_embedding_configs",
        sa.Column(
            "execution_id",
            sa.Uuid(),
            sa.ForeignKey("executions.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column(
            "configuration_id",
            sa.Uuid(),
            sa.ForeignKey("ai_configurations.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "bound_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_execution_embedding_config",
        "execution_embedding_configs",
        ["configuration_id"],
    )
    op.execute("""
        CREATE FUNCTION guard_published_ai_configuration() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'INSERT' THEN
                IF NEW.published_at IS NOT NULL AND NEW.verification IS NULL THEN
                    RAISE EXCEPTION 'Missing provider verification' USING ERRCODE='23514';
                END IF;
                RETURN NEW;
            END IF;
            IF OLD.published_at IS NOT NULL THEN
                RAISE EXCEPTION 'Published configuration is immutable' USING ERRCODE='23514';
            END IF;
            IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
            IF NEW.published_at IS NOT NULL AND NEW.verification IS NULL THEN
                RAISE EXCEPTION 'Missing provider verification' USING ERRCODE='23514';
            END IF;
            RETURN NEW;
        END $$""")
    op.execute("""CREATE TRIGGER guard_ai_publication BEFORE INSERT OR UPDATE OR DELETE
        ON ai_configurations FOR EACH ROW EXECUTE FUNCTION guard_published_ai_configuration()""")


def downgrade() -> None:
    op.execute("DROP TRIGGER guard_ai_publication ON ai_configurations")
    op.execute("DROP FUNCTION guard_published_ai_configuration()")
    op.drop_table("execution_embedding_configs")
    for name in CONSTRAINTS:
        op.drop_constraint(name, "ai_configurations", type_="check")
    op.drop_column("ai_configurations", "verification")
