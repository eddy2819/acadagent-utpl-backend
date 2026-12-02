"""Adapt study plans and courses to database design V3."""

import sqlalchemy as sa
from alembic import op

revision = "c4e29a7f103b"
down_revision = "03afd65db874"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "study_plans",
        sa.Column("delivery_mode", sa.Text(), nullable=True),
    )

    op.add_column(
        "study_plans",
        sa.Column("cycle_count", sa.SmallInteger(), nullable=True),
    )

    op.add_column(
        "study_plan_courses",
        sa.Column("cycle", sa.SmallInteger(), nullable=True),
    )

    op.add_column(
        "study_plan_courses",
        sa.Column("curricular_group", sa.Text(), nullable=True),
    )

    op.create_check_constraint(
        "ck_study_plans_delivery_mode_not_blank",
        "study_plans",
        "delivery_mode IS NULL OR length(trim(delivery_mode)) > 0",
    )

    op.create_check_constraint(
        "ck_study_plans_cycle_count_positive",
        "study_plans",
        "cycle_count IS NULL OR cycle_count > 0",
    )

    op.create_check_constraint(
        "ck_study_plan_courses_cycle_positive",
        "study_plan_courses",
        "cycle IS NULL OR cycle > 0",
    )

    op.create_check_constraint(
        "ck_study_plan_courses_group_not_blank",
        "study_plan_courses",
        "curricular_group IS NULL OR length(trim(curricular_group)) > 0",
    )

    op.drop_constraint(
        "uq_study_plans_program_version",
        "study_plans",
        type_="unique",
    )

    op.create_unique_constraint(
        "uq_study_plans_program_mode_version",
        "study_plans",
        ["program_code", "delivery_mode", "version"],
    )


def downgrade() -> None:
    connection = op.get_bind()

    has_duplicates = connection.scalar(
        sa.text(
            """
            SELECT EXISTS (
                SELECT 1
                FROM study_plans
                GROUP BY program_code, version
                HAVING COUNT(*) > 1
            )
            """
        )
    )

    if has_duplicates:
        raise RuntimeError(
            "Cannot restore the previous uniqueness constraint: "
            "multiple study plans share program_code and version."
        )

    op.drop_constraint(
        "uq_study_plans_program_mode_version",
        "study_plans",
        type_="unique",
    )

    op.create_unique_constraint(
        "uq_study_plans_program_version",
        "study_plans",
        ["program_code", "version"],
    )

    op.drop_constraint(
        "ck_study_plan_courses_group_not_blank",
        "study_plan_courses",
        type_="check",
    )

    op.drop_constraint(
        "ck_study_plan_courses_cycle_positive",
        "study_plan_courses",
        type_="check",
    )

    op.drop_constraint(
        "ck_study_plans_cycle_count_positive",
        "study_plans",
        type_="check",
    )

    op.drop_constraint(
        "ck_study_plans_delivery_mode_not_blank",
        "study_plans",
        type_="check",
    )

    op.drop_column("study_plan_courses", "curricular_group")
    op.drop_column("study_plan_courses", "cycle")
    op.drop_column("study_plans", "cycle_count")
    op.drop_column("study_plans", "delivery_mode")
