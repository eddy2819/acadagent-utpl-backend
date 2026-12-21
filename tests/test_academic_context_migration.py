"""Ejecuta la cadena Alembic en un esquema transaccional aislado."""

import importlib
import os
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, text

from src.db.session import get_engine


@pytest.mark.skipif(
    os.getenv("ACADAGENT_TEST_POSTGRES") != "1", reason="Requiere PostgreSQL aislado"
)
def test_upgrade_preserves_existing_records():
    modules = [
        importlib.import_module("migrations.versions." + p.stem)
        for p in Path("migrations/versions").glob("*.py")
    ]
    by_parent = {m.down_revision: m for m in modules}
    with get_engine().connect() as conn:
        tx = conn.begin()
        name = "test_migration_" + uuid4().hex
        conn.exec_driver_sql(f'CREATE SCHEMA "{name}"')
        conn.exec_driver_sql(f'SET LOCAL search_path TO "{name}", pg_catalog')
        try:
            with Operations.context(MigrationContext.configure(conn)):
                parent = None
                while parent != "ce184ac8b201":
                    module = by_parent[parent]
                    module.upgrade()
                    parent = module.revision
                # Registros demo anteriores a la migración; sin modificar la BD real.
                ids = {
                    key: uuid4()
                    for key in ("user", "program", "plan", "case", "course")
                }
                conn.execute(
                    text(
                        "INSERT INTO users (id,email,password_hash,is_active) VALUES (:user,'legacy@example.test','test-only',true)"
                    ),
                    ids,
                )
                conn.execute(
                    text(
                        "INSERT INTO academic_programs (id,code,name) VALUES (:program,'LEGACY','Carrera histórica demo')"
                    ),
                    ids,
                )
                conn.execute(
                    text(
                        "INSERT INTO study_plans (id,program_id,version,valid_from) VALUES (:plan,:program,'demo','2020-01-01')"
                    ),
                    ids,
                )
                conn.execute(
                    text(
                        "INSERT INTO study_plan_courses (id,study_plan_id,code,name,credits,hours) VALUES (:course,:plan,'DEMO','Asignatura demo',3,144)"
                    ),
                    ids,
                )
                conn.execute(
                    text(
                        "INSERT INTO case_files (id,applicant_id,target_study_plan_id,process_type) VALUES (:case,:user,:plan,'proposal_validation')"
                    ),
                    ids,
                )
                before = conn.scalar(
                    text(
                        "SELECT md5(row_to_json(c)::text) FROM study_plan_courses c WHERE id=:course"
                    ),
                    ids,
                )
                by_parent[parent].upgrade()
                assert before == conn.scalar(
                    text(
                        "SELECT md5(row_to_json(c)::text) FROM study_plan_courses c WHERE id=:course"
                    ),
                    ids,
                )
                assert (
                    conn.scalar(
                        text("SELECT count(*) FROM case_files WHERE id=:case"), ids
                    )
                    == 1
                )
                assert (
                    conn.scalar(text("SELECT count(*) FROM course_prerequisites")) == 0
                )
                assert "academic_snapshot" in {
                    c["name"] for c in inspect(conn).get_columns("tic_contexts")
                }
        finally:
            tx.rollback()
