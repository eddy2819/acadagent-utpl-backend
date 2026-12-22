"""Institutional syllabus drafts, revisions and validity constraints."""

from alembic import op

import sqlalchemy as sa

from sqlalchemy.dialects import postgresql


revision = "a91c72de4601"

down_revision = "f82d93b75c41"

branch_labels = None

depends_on = None


def upgrade() -> None:
    connection = op.get_bind()

    duplicates = connection.execute(
        sa.text(
            """
            SELECT 1
            FROM target_syllabi
            GROUP BY
                study_plan_course_id,
                document_version_id
            HAVING COUNT(*) > 1
            LIMIT 1
            """
        )
    ).first()

    if duplicates is not None:
        raise RuntimeError(
            "Existen sílabos duplicados. "
            "Revisa los registros antes de migrar."
        )

    overlaps = connection.execute(
        sa.text(
            """
            SELECT 1
            FROM target_syllabi a
            JOIN target_syllabi b
              ON a.study_plan_course_id =
                 b.study_plan_course_id
             AND a.id < b.id
            WHERE daterange(
                a.valid_from,
                a.valid_until,
                '[]'
            ) && daterange(
                b.valid_from,
                b.valid_until,
                '[]'
            )
            LIMIT 1
            """
        )
    ).first()

    if overlaps is not None:
        raise RuntimeError(
            "Existen períodos de sílabos superpuestos. "
            "Se requiere revisión institucional."
        )

    op.execute(
        "CREATE EXTENSION IF NOT EXISTS btree_gist"
    )

    op.add_column(
        "target_syllabi",
        sa.Column(
            "academic_source_id",
            sa.Uuid(),
            nullable=True,
        ),
    )

    op.create_foreign_key(
        "fk_target_syllabi_academic_source",
        "target_syllabi",
        "academic_sources",
        ["academic_source_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_index(
        "ix_target_syllabi_academic_source_id",
        "target_syllabi",
        ["academic_source_id"],
    )

    op.create_unique_constraint(
        "uq_target_syllabus_course_document",
        "target_syllabi",
        [
            "study_plan_course_id",
            "document_version_id",
        ],
    )

    op.execute(
        """
        ALTER TABLE target_syllabi
        ADD CONSTRAINT ex_target_syllabus_validity
        EXCLUDE USING gist (
            study_plan_course_id WITH =,
            daterange(
                valid_from,
                valid_until,
                '[]'
            ) WITH &&
        )
        """
    )

    op.create_table(
        "syllabus_drafts",

        sa.Column(
            "id",
            sa.Uuid(),
            primary_key=True,
        ),

        sa.Column(
            "study_plan_course_id",
            sa.Uuid(),
            sa.ForeignKey(
                "study_plan_courses.id",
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
            nullable=False,
        ),

        sa.Column(
            "document_version_id",
            sa.Uuid(),
            sa.ForeignKey(
                "document_versions.id",
                ondelete="RESTRICT",
            ),
            nullable=False,
        ),

        sa.Column(
            "document_sha256",
            sa.String(64),
            nullable=False,
        ),

        sa.Column(
            "status",
            sa.Text(),
            nullable=False,
        ),

        sa.Column(
            "revision",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "facts",
            postgresql.JSONB(),
            nullable=False,
        ),

        sa.Column(
            "extraction_metadata",
            postgresql.JSONB(),
            nullable=False,
        ),

        sa.Column(
            "created_by",
            sa.Uuid(),
            sa.ForeignKey(
                "users.id",
                ondelete="RESTRICT",
            ),
            nullable=False,
        ),

        sa.Column(
            "reviewed_by",
            sa.Uuid(),
            sa.ForeignKey(
                "users.id",
                ondelete="RESTRICT",
            ),
            nullable=True,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),

        sa.Column(
            "reviewed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.Column(
            "target_syllabus_id",
            sa.Uuid(),
            sa.ForeignKey(
                "target_syllabi.id",
                ondelete="RESTRICT",
            ),
            unique=True,
            nullable=True,
        ),

        sa.UniqueConstraint(
            "study_plan_course_id",
            "document_version_id",
            name="uq_syllabus_draft_course_document",
        ),

        sa.CheckConstraint(
            "revision >= 1",
            name="ck_syllabus_draft_revision",
        ),

        sa.CheckConstraint(
            "status IN ("
            "'pending_review',"
            "'corrected',"
            "'approved',"
            "'rejected'"
            ")",
            name="ck_syllabus_draft_status",
        ),

        sa.CheckConstraint(
            "jsonb_typeof(facts) = 'array'",
            name="ck_syllabus_draft_facts",
        ),

        sa.CheckConstraint(
            "jsonb_typeof(extraction_metadata) = 'object'",
            name="ck_syllabus_draft_metadata",
        ),

        sa.CheckConstraint(
            "(status = 'approved') = "
            "(target_syllabus_id IS NOT NULL)",
            name="ck_syllabus_draft_publication",
        ),
    )

    op.create_index(
        "ix_syllabus_drafts_study_plan_course_id",
        "syllabus_drafts",
        ["study_plan_course_id"],
    )

    op.create_index(
        "ix_syllabus_drafts_status",
        "syllabus_drafts",
        ["status"],
    )

    op.create_table(
        "syllabus_revisions",

        sa.Column(
            "id",
            sa.Uuid(),
            primary_key=True,
        ),

        sa.Column(
            "draft_id",
            sa.Uuid(),
            sa.ForeignKey(
                "syllabus_drafts.id",
                ondelete="RESTRICT",
            ),
            nullable=False,
        ),

        sa.Column(
            "revision",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "action",
            sa.Text(),
            nullable=False,
        ),

        sa.Column(
            "facts",
            postgresql.JSONB(),
            nullable=False,
        ),

        sa.Column(
            "observation",
            sa.Text(),
            nullable=True,
        ),

        sa.Column(
            "actor_id",
            sa.Uuid(),
            sa.ForeignKey(
                "users.id",
                ondelete="RESTRICT",
            ),
            nullable=False,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),

        sa.UniqueConstraint(
            "draft_id",
            "revision",
            name="uq_syllabus_revision_number",
        ),

        sa.CheckConstraint(
            "revision >= 1",
            name="ck_syllabus_revision_positive",
        ),

        sa.CheckConstraint(
            "jsonb_typeof(facts) = 'array'",
            name="ck_syllabus_revision_facts",
        ),

        sa.CheckConstraint(
            "action IN ("
            "'extracted',"
            "'corrected',"
            "'approved',"
            "'rejected'"
            ")",
            name="ck_syllabus_revision_action",
        ),
    )

    op.create_index(
        "ix_syllabus_revisions_draft_id",
        "syllabus_revisions",
        ["draft_id"],
    )


def downgrade() -> None:
    op.drop_table(
        "syllabus_revisions"
    )

    op.drop_table(
        "syllabus_drafts"
    )

    op.drop_constraint(
        "ex_target_syllabus_validity",
        "target_syllabi",
    )

    op.drop_constraint(
        "uq_target_syllabus_course_document",
        "target_syllabi",
        type_="unique",
    )

    op.drop_index(
        "ix_target_syllabi_academic_source_id",
        table_name="target_syllabi",
    )

    op.drop_constraint(
        "fk_target_syllabi_academic_source",
        "target_syllabi",
        type_="foreignkey",
    )

    op.drop_column(
        "target_syllabi",
        "academic_source_id",
    )
