"""Precarga TIC y configuración por plan, sin importar catálogos ni mallas."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "d92a4e6b810f"
down_revision = "ce184ac8b201"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "study_plans", sa.Column("graduation_language_requirement", sa.Text())
    )
    op.create_unique_constraint(
        "uq_course_id_plan", "study_plan_courses", ["id", "study_plan_id"]
    )
    op.create_table(
        "course_prerequisites",
        sa.Column("course_id", sa.Uuid(), primary_key=True),
        sa.Column("prerequisite_id", sa.Uuid(), primary_key=True),
        sa.Column("study_plan_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["course_id", "study_plan_id"],
            ["study_plan_courses.id", "study_plan_courses.study_plan_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["prerequisite_id", "study_plan_id"],
            ["study_plan_courses.id", "study_plan_courses.study_plan_id"],
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "course_id <> prerequisite_id", name="ck_prerequisite_not_self"
        ),
    )
    op.create_index("ix_prerequisites_plan", "course_prerequisites", ["study_plan_id"])
    for column, table in (
        ("survey_version_id", "tic_survey_versions"),
        ("rubric_version_id", "rubric_versions"),
        ("extended_rubric_version_id", "rubric_versions"),
        ("rule_version_id", "rule_versions"),
    ):
        op.add_column("tic_call_study_plans", sa.Column(column, sa.Uuid()))
        op.create_foreign_key(
            "fk_call_plan_" + column,
            "tic_call_study_plans",
            table,
            [column],
            ["id"],
            ondelete="RESTRICT",
        )
    op.add_column(
        "tic_call_study_plans",
        sa.Column(
            "required_proposals", sa.Integer(), nullable=False, server_default="2"
        ),
    )
    op.add_column(
        "tic_call_study_plans",
        sa.Column(
            "profile_required", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )
    op.create_check_constraint(
        "ck_call_plan_proposals",
        "tic_call_study_plans",
        "required_proposals BETWEEN 1 AND 2",
    )
    # La versión exacta deja de depender exclusivamente de la encuesta global.
    op.create_foreign_key(
        "fk_profile_call",
        "tic_academic_profiles",
        "tic_calls",
        ["tic_call_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_profile_survey",
        "tic_academic_profiles",
        "tic_survey_versions",
        ["survey_version_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.drop_constraint(
        "fk_tic_profiles_call_survey", "tic_academic_profiles", type_="foreignkey"
    )
    op.add_column(
        "tic_contexts",
        sa.Column("academic_snapshot", postgresql.JSONB(none_as_null=True)),
    )
    op.add_column(
        "tic_contexts", sa.Column("academic_confirmed_at", sa.DateTime(timezone=True))
    )
    install_guards()
    profile_uniqueness(per_plan=True)


def profile_uniqueness(*, per_plan):
    columns = ["student_id", "tic_call_id"] + (["study_plan_id"] if per_plan else [])
    op.drop_constraint(
        "uq_tic_profiles_student_call_version", "tic_academic_profiles", type_="unique"
    )
    op.create_unique_constraint(
        "uq_tic_profiles_student_call_version",
        "tic_academic_profiles",
        [*columns, "version_number"],
    )
    for status in ("draft", "submitted"):
        name = "uq_tic_profiles_active_" + status
        op.drop_index(name, table_name="tic_academic_profiles")
        op.create_index(
            name,
            "tic_academic_profiles",
            columns,
            unique=True,
            postgresql_where=sa.text(f"status = '{status}'"),
        )


def install_guards():
    op.execute("""CREATE FUNCTION check_tic_profile_configuration() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE expected uuid;
    BEGIN
      IF TG_OP='UPDATE' THEN
        IF (NEW.student_id,NEW.study_plan_id,NEW.tic_call_id,NEW.survey_version_id) IS NOT DISTINCT FROM
           (OLD.student_id,OLD.study_plan_id,OLD.tic_call_id,OLD.survey_version_id) THEN RETURN NEW; END IF;
        RAISE EXCEPTION 'La identidad del perfil es inmutable' USING ERRCODE='23514';
      END IF;
      SELECT COALESCE(l.survey_version_id,c.survey_version_id) INTO expected
        FROM tic_calls c JOIN tic_call_study_plans l ON l.tic_call_id=c.id
        WHERE c.id=NEW.tic_call_id AND l.study_plan_id=NEW.study_plan_id AND l.is_active
        FOR SHARE OF c,l;
      IF expected IS NULL OR expected<>NEW.survey_version_id THEN
        RAISE EXCEPTION 'Encuesta incompatible con la configuración del plan' USING ERRCODE='23514';
      END IF;
      RETURN NEW;
    END $$""")
    op.execute(
        "CREATE TRIGGER check_tic_profile_configuration BEFORE INSERT OR UPDATE ON tic_academic_profiles FOR EACH ROW EXECUTE FUNCTION check_tic_profile_configuration()"
    )
    op.execute("""CREATE FUNCTION protect_tic_call_survey() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF NEW.survey_version_id IS DISTINCT FROM OLD.survey_version_id AND (
        EXISTS (SELECT 1 FROM tic_contexts WHERE tic_call_id=OLD.id)
        OR EXISTS (SELECT 1 FROM tic_academic_profiles WHERE tic_call_id=OLD.id)
      ) THEN RAISE EXCEPTION 'La encuesta de la convocatoria ya está en uso' USING ERRCODE='23514'; END IF;
      RETURN NEW;
    END $$""")
    op.execute(
        "CREATE TRIGGER protect_tic_call_survey BEFORE UPDATE ON tic_calls FOR EACH ROW EXECUTE FUNCTION protect_tic_call_survey()"
    )
    op.execute("""CREATE FUNCTION protect_tic_configuration() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF (to_jsonb(NEW) - ARRAY['is_active','updated_at']) IS DISTINCT FROM
         (to_jsonb(OLD) - ARRAY['is_active','updated_at']) AND (
        EXISTS (SELECT 1 FROM tic_contexts WHERE tic_call_id=OLD.tic_call_id AND study_plan_id=OLD.study_plan_id)
        OR EXISTS (SELECT 1 FROM tic_academic_profiles WHERE tic_call_id=OLD.tic_call_id AND study_plan_id=OLD.study_plan_id)
      ) THEN RAISE EXCEPTION 'La configuración tiene solicitudes o respuestas' USING ERRCODE='23514'; END IF;
      RETURN NEW;
    END $$""")
    op.execute(
        "CREATE TRIGGER protect_tic_configuration BEFORE UPDATE ON tic_call_study_plans FOR EACH ROW EXECUTE FUNCTION protect_tic_configuration()"
    )
    op.execute("""CREATE FUNCTION protect_tic_version() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF (to_jsonb(OLD)->>TG_ARGV[0]) IS NOT NULL THEN
        IF TG_OP='DELETE' OR to_jsonb(NEW) IS DISTINCT FROM to_jsonb(OLD) THEN
          RAISE EXCEPTION 'La versión publicada es inmutable; crea otra versión' USING ERRCODE='23514';
        END IF;
      END IF;
      IF TG_OP='DELETE' THEN RETURN OLD; END IF;
      RETURN NEW;
    END $$""")
    for table, field in (
        ("tic_survey_versions", "published_at"),
        ("rubric_versions", "published_at"),
        ("rule_versions", "approved_at"),
    ):
        op.execute(
            f"CREATE TRIGGER protect_tic_version BEFORE UPDATE OR DELETE ON {table} FOR EACH ROW EXECUTE FUNCTION protect_tic_version('{field}')"
        )
    op.execute("""CREATE FUNCTION protect_tic_history() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF TG_TABLE_NAME='tic_contexts' THEN
        IF EXISTS (SELECT 1 FROM submissions WHERE id=OLD.submission_id AND submitted_at IS NOT NULL) THEN
          RAISE EXCEPTION 'El contexto presentado es inmutable' USING ERRCODE='23514';
        END IF;
      ELSIF TG_TABLE_NAME='tic_academic_profiles' THEN
        IF OLD.status <> 'draft' AND (TG_OP='DELETE' OR
          (to_jsonb(NEW)-ARRAY['status','updated_at']) IS DISTINCT FROM (to_jsonb(OLD)-ARRAY['status','updated_at'])
          OR NEW.status NOT IN ('submitted','superseded')) THEN
          RAISE EXCEPTION 'Las respuestas presentadas son inmutables' USING ERRCODE='23514';
        END IF;
      END IF;
      IF TG_OP='DELETE' THEN RETURN OLD; END IF;
      RETURN NEW;
    END $$""")
    for table in ("tic_contexts", "tic_academic_profiles"):
        op.execute(
            f"CREATE TRIGGER protect_tic_history BEFORE UPDATE OR DELETE ON {table} FOR EACH ROW EXECUTE FUNCTION protect_tic_history()"
        )
    op.execute("""CREATE FUNCTION protect_tic_curriculum() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE pid uuid;
    BEGIN
      IF TG_TABLE_NAME='study_plans' THEN pid=OLD.id;
      ELSE pid=COALESCE(NEW.study_plan_id,OLD.study_plan_id); END IF;
      PERFORM id FROM study_plans WHERE id=pid FOR UPDATE;
      IF EXISTS (SELECT 1 FROM tic_contexts c JOIN submissions s ON s.id=c.submission_id
                 WHERE c.study_plan_id=pid AND s.submitted_at IS NOT NULL) THEN
        RAISE EXCEPTION 'La malla tiene entregas presentadas; crea otra versión' USING ERRCODE='23514';
      END IF;
      IF TG_OP='DELETE' THEN RETURN OLD; END IF;
      RETURN NEW;
    END $$""")
    op.execute(
        "CREATE TRIGGER protect_tic_curriculum BEFORE UPDATE OR DELETE ON study_plans FOR EACH ROW EXECUTE FUNCTION protect_tic_curriculum()"
    )
    for table in ("study_plan_courses", "course_prerequisites"):
        op.execute(
            f"CREATE TRIGGER protect_tic_curriculum BEFORE INSERT OR UPDATE OR DELETE ON {table} FOR EACH ROW EXECUTE FUNCTION protect_tic_curriculum()"
        )


def downgrade():
    # Se rechaza la reversión que perdería configuración, respuestas o trazabilidad.
    op.execute("""DO $$ BEGIN
      IF EXISTS (SELECT 1 FROM tic_contexts WHERE academic_snapshot IS NOT NULL OR academic_confirmed_at IS NOT NULL)
      OR EXISTS (SELECT 1 FROM tic_call_study_plans WHERE survey_version_id IS NOT NULL OR rubric_version_id IS NOT NULL OR extended_rubric_version_id IS NOT NULL OR rule_version_id IS NOT NULL OR profile_required OR required_proposals<>2)
      OR EXISTS (SELECT 1 FROM course_prerequisites)
      OR EXISTS (SELECT 1 FROM study_plans WHERE graduation_language_requirement IS NOT NULL)
      OR EXISTS (SELECT 1 FROM tic_academic_profiles p JOIN tic_calls c ON c.id=p.tic_call_id WHERE p.survey_version_id<>c.survey_version_id)
      OR EXISTS (SELECT 1 FROM tic_academic_profiles GROUP BY student_id,tic_call_id,version_number HAVING count(*)>1)
      OR EXISTS (SELECT 1 FROM tic_academic_profiles WHERE status IN ('draft','submitted') GROUP BY student_id,tic_call_id,status HAVING count(*)>1)
      THEN RAISE EXCEPTION 'Downgrade bloqueado: existen datos del nuevo modelo'; END IF;
    END $$""")
    profile_uniqueness(per_plan=False)
    for table, trigger in (
        ("tic_academic_profiles", "check_tic_profile_configuration"),
        ("tic_calls", "protect_tic_call_survey"),
        ("tic_call_study_plans", "protect_tic_configuration"),
        ("tic_survey_versions", "protect_tic_version"),
        ("rubric_versions", "protect_tic_version"),
        ("rule_versions", "protect_tic_version"),
        ("tic_contexts", "protect_tic_history"),
        ("tic_academic_profiles", "protect_tic_history"),
        ("study_plans", "protect_tic_curriculum"),
        ("study_plan_courses", "protect_tic_curriculum"),
        ("course_prerequisites", "protect_tic_curriculum"),
    ):
        op.execute(f"DROP TRIGGER {trigger} ON {table}")
    for function in (
        "check_tic_profile_configuration",
        "protect_tic_call_survey",
        "protect_tic_configuration",
        "protect_tic_version",
        "protect_tic_history",
        "protect_tic_curriculum",
    ):
        op.execute(f"DROP FUNCTION {function}()")
    op.drop_column("tic_contexts", "academic_confirmed_at")
    op.drop_column("tic_contexts", "academic_snapshot")
    op.create_foreign_key(
        "fk_tic_profiles_call_survey",
        "tic_academic_profiles",
        "tic_calls",
        ["tic_call_id", "survey_version_id"],
        ["id", "survey_version_id"],
        ondelete="RESTRICT",
    )
    op.drop_constraint("fk_profile_call", "tic_academic_profiles", type_="foreignkey")
    op.drop_constraint("fk_profile_survey", "tic_academic_profiles", type_="foreignkey")
    op.drop_constraint("ck_call_plan_proposals", "tic_call_study_plans", type_="check")
    for column in (
        "survey_version_id",
        "rubric_version_id",
        "extended_rubric_version_id",
        "rule_version_id",
    ):
        op.drop_constraint(
            "fk_call_plan_" + column, "tic_call_study_plans", type_="foreignkey"
        )
        op.drop_column("tic_call_study_plans", column)
    op.drop_column("tic_call_study_plans", "required_proposals")
    op.drop_column("tic_call_study_plans", "profile_required")
    op.drop_table("course_prerequisites")
    op.drop_constraint("uq_course_id_plan", "study_plan_courses", type_="unique")
    op.drop_column("study_plans", "graduation_language_requirement")
