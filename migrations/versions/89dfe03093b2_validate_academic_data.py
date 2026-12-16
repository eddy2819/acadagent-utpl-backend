"""Validate process, fragment order and syllabus contents without rewriting data."""

from alembic import op

revision = "89dfe03093b2"
down_revision = "22e9f205def2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Los datos incompatibles detienen la migración sin borrado ni conversión.
    op.create_check_constraint(
        "ck_case_files_supported_process",
        "case_files",
        "process_type IN ('course_equivalency', 'proposal_validation')",
    )
    op.drop_constraint(
        "ck_case_files_process_type_not_blank", "case_files", type_="check"
    )
    op.create_unique_constraint(
        "uq_fragment_processing_sequence",
        "source_fragments",
        ["processing_id", "sequence_number"],
    )
    op.create_check_constraint(
        "ck_syllabi_nonempty_contents",
        "target_syllabi",
        "minimum_contents NOT IN ('{}'::jsonb, '[]'::jsonb)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_syllabi_nonempty_contents", "target_syllabi", type_="check")
    op.drop_constraint(
        "uq_fragment_processing_sequence", "source_fragments", type_="unique"
    )
    op.create_check_constraint(
        "ck_case_files_process_type_not_blank",
        "case_files",
        "length(trim(process_type)) > 0",
    )
    op.drop_constraint("ck_case_files_supported_process", "case_files", type_="check")
