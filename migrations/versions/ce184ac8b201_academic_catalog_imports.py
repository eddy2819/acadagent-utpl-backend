"""Normalización académica e importación previa al expediente."""

import sqlalchemy as sa
from alembic import op

revision = "ce184ac8b201"
down_revision = "7b490fc26e10"
branch_labels = None
depends_on = None

STATUS_FIELDS = (
    ("case_files", "current_status", "ck_case_files_current_status"),
    (
        "case_file_status_history",
        "previous_status",
        "ck_case_file_history_previous_status",
    ),
    ("case_file_status_history", "new_status", "ck_case_file_history_new_status"),
)


def case_status(*, allow_draft: bool):
    values = "'received','pending_information','in_analysis','in_review','resolved','communicated'"
    if allow_draft:
        values += ",'draft'"
    for table, col, name in STATUS_FIELDS:
        op.drop_constraint(name, table, type_="check")
        op.create_check_constraint(name, table, f"{col} IN ({values})")
    op.alter_column(
        "case_files",
        "current_status",
        server_default="draft" if allow_draft else "received",
    )


def upgrade():
    # Evitar la consolidación silenciosa de carreras diferentes con el mismo código.
    op.execute("""DO $$ BEGIN
        IF EXISTS (SELECT 1 FROM study_plans GROUP BY upper(trim(program_code))
        HAVING count(DISTINCT lower(trim(program_name)))>1) THEN
            RAISE EXCEPTION 'Revisar nombres de carrera incompatibles antes de migrar';
        END IF;
    END $$""")
    op.execute("""CREATE TABLE academic_programs (
    id UUID NOT NULL, 
    code VARCHAR(50) NOT NULL, 
    name VARCHAR(200) NOT NULL, 
    description VARCHAR(1000), 
    is_active BOOLEAN DEFAULT true NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_academic_programs_code CHECK (code ~ '^[A-Z0-9][A-Z0-9_-]*$'), 
    CONSTRAINT ck_academic_programs_name CHECK (length(trim(name))>0), 
    UNIQUE (code)
)""")
    op.execute("""CREATE TABLE delivery_modes (
    id UUID NOT NULL, 
    code VARCHAR(50) NOT NULL, 
    name VARCHAR(200) NOT NULL, 
    description VARCHAR(1000), 
    is_active BOOLEAN DEFAULT true NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_delivery_modes_code CHECK (code ~ '^[A-Z0-9][A-Z0-9_-]*$'), 
    CONSTRAINT ck_delivery_modes_name CHECK (length(trim(name))>0), 
    UNIQUE (code)
)""")
    op.execute(
        """CREATE UNIQUE INDEX uq_delivery_modes_name ON delivery_modes (lower(name))"""
    )
    op.execute("""INSERT INTO academic_programs(id,code,name)
        SELECT gen_random_uuid(),upper(trim(program_code)),min(trim(program_name))
        FROM study_plans GROUP BY upper(trim(program_code))""")
    op.execute("""INSERT INTO delivery_modes(id,code,name)
        SELECT gen_random_uuid(),'MODE_'||upper(replace(gen_random_uuid()::text,'-','')),min(trim(delivery_mode))
        FROM study_plans WHERE delivery_mode IS NOT NULL GROUP BY lower(trim(delivery_mode))""")
    table = "study_plans"
    op.add_column(table, sa.Column("program_id", sa.Uuid()))
    op.add_column(table, sa.Column("delivery_mode_id", sa.Uuid()))
    op.add_column(table, sa.Column("admission_from", sa.Date()))
    op.add_column(table, sa.Column("admission_until", sa.Date()))
    op.add_column(
        table,
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    for field in ("created_at", "updated_at"):
        op.add_column(
            table,
            sa.Column(
                field,
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
        )
    op.execute(
        "UPDATE study_plans s SET program_id=p.id FROM academic_programs p WHERE p.code=upper(trim(s.program_code))"
    )
    op.execute(
        "UPDATE study_plans s SET delivery_mode_id=m.id FROM delivery_modes m WHERE lower(m.name)=lower(trim(s.delivery_mode))"
    )
    op.alter_column(table, "program_id", nullable=False)
    op.create_foreign_key(
        "fk_plan_program",
        table,
        "academic_programs",
        ["program_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_plan_mode",
        table,
        "delivery_modes",
        ["delivery_mode_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index("ix_study_plans_delivery_mode_id", table, ["delivery_mode_id"])
    op.create_check_constraint(
        "ck_plan_admission_dates",
        table,
        "admission_until IS NULL OR admission_from IS NULL OR admission_until >= admission_from",
    )
    op.drop_constraint("uq_study_plans_program_mode_version", table, type_="unique")
    op.create_unique_constraint(
        "uq_study_plans_program_mode_version",
        table,
        ["program_id", "delivery_mode_id", "version"],
    )
    op.create_index(
        "uq_study_plan_unknown_mode",
        table,
        ["program_id", "version"],
        unique=True,
        postgresql_where=sa.text("delivery_mode_id IS NULL"),
    )
    for field in ("program_code", "program_name", "delivery_mode"):
        op.drop_column(table, field)
    case_status(allow_draft=True)
    op.create_unique_constraint(
        "uq_case_owner_process", "case_files", ["id", "applicant_id", "process_type"]
    )
    op.create_unique_constraint(
        "uq_document_version_owner", "document_versions", ["id", "uploaded_by"]
    )
    op.create_unique_constraint(
        "uq_proposal_version_submission",
        "tic_proposal_versions",
        ["id", "submission_id"],
    )
    op.execute("""CREATE TABLE student_academic_records (
    id UUID NOT NULL, 
    student_id UUID NOT NULL, 
    study_plan_id UUID NOT NULL, 
    admission_period_id UUID, 
    current_cycle SMALLINT, 
    status VARCHAR(11) DEFAULT 'active' NOT NULL, 
    is_primary BOOLEAN DEFAULT false NOT NULL, 
    started_at DATE, 
    ended_at DATE, 
    data_source VARCHAR(17) DEFAULT 'student' NOT NULL, 
    identification_method VARCHAR(19) DEFAULT 'manual' NOT NULL, 
    verification_status VARCHAR(8) DEFAULT 'declared' NOT NULL, 
    verified_at TIMESTAMP WITH TIME ZONE, 
    verified_by UUID, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_record_cycle CHECK (current_cycle IS NULL OR current_cycle > 0), 
    CONSTRAINT ck_record_dates CHECK (ended_at IS NULL OR (started_at IS NOT NULL AND ended_at >= started_at)), 
    CONSTRAINT ck_record_primary_active CHECK (NOT is_primary OR status='active'), 
    CONSTRAINT ck_record_active_dates CHECK (status <> 'active' OR ended_at IS NULL), 
    CONSTRAINT ck_record_verification CHECK ((verification_status='verified' AND verified_at IS NOT NULL AND (verified_by IS NOT NULL OR data_source='institutional_api')) OR (verification_status<>'verified' AND verified_at IS NULL AND verified_by IS NULL)), 
    CONSTRAINT ck_record_no_self_verification CHECK (verified_by IS NULL OR verified_by<>student_id), 
    FOREIGN KEY(student_id) REFERENCES users (id) ON DELETE RESTRICT, 
    FOREIGN KEY(study_plan_id) REFERENCES study_plans (id) ON DELETE RESTRICT, 
    FOREIGN KEY(admission_period_id) REFERENCES academic_periods (id) ON DELETE RESTRICT, 
    CONSTRAINT ck_record_status CHECK (status IN ('active', 'inactive', 'graduated', 'withdrawn', 'transferred')), 
    CONSTRAINT ck_record_source CHECK (data_source IN ('student', 'document', 'administrator', 'institutional_api')), 
    CONSTRAINT ck_record_identification CHECK (identification_method IN ('manual', 'admission_period', 'course_matching', 'document_extraction', 'institutional_sync')), 
    CONSTRAINT ck_record_verification_status CHECK (verification_status IN ('pending', 'declared', 'verified', 'rejected')), 
    FOREIGN KEY(verified_by) REFERENCES users (id) ON DELETE RESTRICT
)""")
    op.execute(
        """CREATE INDEX ix_student_academic_records_student_id ON student_academic_records (student_id)"""
    )
    op.execute(
        """CREATE INDEX ix_student_academic_records_study_plan_id ON student_academic_records (study_plan_id)"""
    )
    op.execute(
        """CREATE UNIQUE INDEX uq_record_active_plan ON student_academic_records (student_id, study_plan_id) WHERE status='active'"""
    )
    op.execute(
        """CREATE UNIQUE INDEX uq_record_primary ON student_academic_records (student_id) WHERE is_primary"""
    )
    op.execute("""CREATE TABLE tic_call_study_plans (
    tic_call_id UUID NOT NULL, 
    study_plan_id UUID NOT NULL, 
    is_active BOOLEAN DEFAULT true NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (tic_call_id, study_plan_id), 
    FOREIGN KEY(tic_call_id) REFERENCES tic_calls (id) ON DELETE RESTRICT, 
    FOREIGN KEY(study_plan_id) REFERENCES study_plans (id) ON DELETE RESTRICT
)""")
    op.execute(
        """CREATE INDEX ix_tic_call_study_plans_study_plan_id ON tic_call_study_plans (study_plan_id)"""
    )
    op.execute("""CREATE TABLE document_imports (
    id UUID NOT NULL, 
    user_id UUID NOT NULL, 
    process_type VARCHAR NOT NULL, 
    status VARCHAR(16) DEFAULT 'created' NOT NULL, 
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    confirmed_at TIMESTAMP WITH TIME ZONE, 
    case_file_id UUID, 
    submission_id UUID, 
    error_code VARCHAR(64), 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT uq_import_identity UNIQUE (id, user_id), 
    CONSTRAINT fk_import_submission FOREIGN KEY(submission_id, case_file_id) REFERENCES submissions (id, case_file_id) ON DELETE RESTRICT, 
    CONSTRAINT fk_import_case_owner FOREIGN KEY(case_file_id, user_id, process_type) REFERENCES case_files (id, applicant_id, process_type) ON DELETE RESTRICT, 
    CONSTRAINT ck_import_process CHECK (process_type IN ('proposal_validation','course_equivalency')), 
    CONSTRAINT ck_import_expiry CHECK (expires_at>created_at), 
    CONSTRAINT ck_import_confirmation CHECK ((status='confirmed' AND confirmed_at IS NOT NULL AND confirmed_at>=created_at AND confirmed_at<expires_at AND submission_id IS NOT NULL AND case_file_id IS NOT NULL) OR (status<>'confirmed' AND confirmed_at IS NULL AND submission_id IS NULL AND case_file_id IS NULL)), 
    CONSTRAINT ck_import_failure CHECK ((status='failed')=(error_code IS NOT NULL)), 
    CONSTRAINT ck_import_error_code CHECK (error_code IS NULL OR error_code ~ '^[A-Za-z0-9_]+$'), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE RESTRICT, 
    CONSTRAINT ck_import_status CHECK (status IN ('created', 'uploading', 'processing', 'ready_for_review', 'confirmed', 'failed', 'cancelled', 'expired'))
)""")
    op.execute(
        """CREATE INDEX ix_document_imports_submission_id ON document_imports (submission_id)"""
    )
    op.execute(
        """CREATE INDEX ix_import_expiry ON document_imports (status, expires_at)"""
    )
    op.execute(
        """CREATE INDEX ix_import_owner_status ON document_imports (user_id, status)"""
    )
    op.execute("""CREATE TABLE document_import_items (
    id UUID NOT NULL, 
    import_id UUID NOT NULL, 
    user_id UUID NOT NULL, 
    document_version_id UUID NOT NULL, 
    document_role VARCHAR(17) NOT NULL, 
    position INTEGER NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT fk_item_import_owner FOREIGN KEY(import_id, user_id) REFERENCES document_imports (id, user_id) ON DELETE CASCADE, 
    CONSTRAINT fk_item_version_owner FOREIGN KEY(document_version_id, user_id) REFERENCES document_versions (id, uploaded_by) ON DELETE RESTRICT, 
    CONSTRAINT uq_import_item_position UNIQUE (import_id, position), 
    CONSTRAINT uq_import_item_version UNIQUE (import_id, document_version_id), 
    CONSTRAINT ck_item_position CHECK (position>=1), 
    CONSTRAINT ck_item_role CHECK (document_role IN ('proposal', 'academic_evidence', 'annex', 'reference'))
)""")
    op.execute(
        """CREATE INDEX ix_document_import_items_document_version_id ON document_import_items (document_version_id)"""
    )
    op.execute("""CREATE TABLE tic_proposal_documents (
    proposal_version_id UUID NOT NULL, 
    document_version_id UUID NOT NULL, 
    submission_id UUID NOT NULL, 
    document_role VARCHAR(9) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (proposal_version_id, document_version_id), 
    CONSTRAINT fk_proposal_doc_version FOREIGN KEY(proposal_version_id, submission_id) REFERENCES tic_proposal_versions (id, submission_id) ON DELETE RESTRICT, 
    CONSTRAINT fk_proposal_doc_attachment FOREIGN KEY(submission_id, document_version_id) REFERENCES submission_documents (submission_id, document_version_id) ON DELETE RESTRICT, 
    CONSTRAINT ck_proposal_doc_role CHECK (document_role IN ('main', 'annex', 'evidence', 'reference'))
)""")
    op.execute(
        """CREATE INDEX ix_proposal_doc_attachment ON tic_proposal_documents (submission_id, document_version_id)"""
    )
    op.execute(
        """CREATE UNIQUE INDEX uq_proposal_main ON tic_proposal_documents (proposal_version_id) WHERE document_role='main'"""
    )


def downgrade():
    # El esquema previo no representa estas filas. Evitar pérdidas al revertir.
    tables = (
        "tic_proposal_documents",
        "document_import_items",
        "document_imports",
        "tic_call_study_plans",
        "student_academic_records",
    )
    conn = op.get_bind()
    for table in tables:
        if conn.scalar(sa.text(f"SELECT EXISTS(SELECT 1 FROM {table})")):
            raise RuntimeError(f"Conservar los datos de {table} antes de revertir.")
    if conn.scalar(
        sa.text("""SELECT EXISTS(SELECT 1 FROM study_plans WHERE admission_from IS NOT NULL OR admission_until IS NOT NULL OR NOT is_active)
        OR EXISTS(SELECT 1 FROM academic_programs p WHERE NOT p.is_active OR p.description IS NOT NULL OR NOT EXISTS(SELECT 1 FROM study_plans s WHERE s.program_id=p.id))
        OR EXISTS(SELECT 1 FROM delivery_modes m WHERE NOT m.is_active OR m.description IS NOT NULL OR m.code NOT LIKE 'MODE_%' OR NOT EXISTS(SELECT 1 FROM study_plans s WHERE s.delivery_mode_id=m.id))""")
    ):
        raise RuntimeError(
            "Los catálogos contienen información que no cabe en el esquema anterior."
        )
    case_status(allow_draft=False)
    for table in tables:
        op.drop_table(table)
    for table, name in (
        ("case_files", "uq_case_owner_process"),
        ("document_versions", "uq_document_version_owner"),
        ("tic_proposal_versions", "uq_proposal_version_submission"),
    ):
        op.drop_constraint(name, table, type_="unique")
    table = "study_plans"
    for field in ("program_code", "program_name", "delivery_mode"):
        op.add_column(table, sa.Column(field, sa.Text()))
    op.execute(
        "UPDATE study_plans s SET program_name=p.name,program_code=p.code FROM academic_programs p WHERE s.program_id=p.id"
    )
    op.execute(
        "UPDATE study_plans s SET delivery_mode=m.name FROM delivery_modes m WHERE s.delivery_mode_id=m.id"
    )
    for field in ("program_code", "program_name"):
        op.alter_column(table, field, nullable=False)
        op.create_check_constraint(
            f"ck_study_plans_{field}_not_blank", table, f"length(trim({field}))>0"
        )
    op.create_check_constraint(
        "ck_study_plans_delivery_mode_not_blank",
        table,
        "delivery_mode IS NULL OR length(trim(delivery_mode))>0",
    )
    for field in (
        "program_id",
        "delivery_mode_id",
        "admission_from",
        "admission_until",
        "is_active",
        "created_at",
        "updated_at",
    ):
        op.drop_column(table, field)
    op.create_unique_constraint(
        "uq_study_plans_program_mode_version",
        table,
        ["program_code", "delivery_mode", "version"],
    )
    op.drop_table("academic_programs")
    op.drop_table("delivery_modes")
