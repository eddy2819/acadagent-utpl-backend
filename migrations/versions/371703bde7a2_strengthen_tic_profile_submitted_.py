"""strengthen tic profile submitted answers constraint

Revision ID: 371703bde7a2
Revises: a3bdaa6c3689
Create Date: 2026-12-16 07:32:24.636742

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '371703bde7a2'
down_revision: Union[str, Sequence[str], None] = 'a3bdaa6c3689'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Rechaza perfiles presentados sin respuestas efectivas."""

    op.drop_constraint(
        "ck_tic_profiles_submitted_answers",
        "tic_academic_profiles",
        type_="check",
    )

    op.create_check_constraint(
        "ck_tic_profiles_submitted_answers",
        "tic_academic_profiles",
        """
        status = 'draft'
        OR jsonb_strip_nulls(academic_answers) <> '{}'::jsonb
        """,
    )


def downgrade() -> None:
    """Restaura la validación anterior de respuestas."""

    op.drop_constraint(
        "ck_tic_profiles_submitted_answers",
        "tic_academic_profiles",
        type_="check",
    )

    op.create_check_constraint(
        "ck_tic_profiles_submitted_answers",
        "tic_academic_profiles",
        """
        status = 'draft'
        OR academic_answers <> '{}'::jsonb
        """,
    )
