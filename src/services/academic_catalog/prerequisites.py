"""Agrega relaciones verificadas sin importar ni actualizar asignaturas."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from src.models import CoursePrerequisite, StudyPlan, StudyPlanCourse
from src.services.proposal_validation.common import audit, invalid


def add_prerequisite(db, pid, course_id, prerequisite_id):
    plan = db.get(StudyPlan, pid, with_for_update=True)
    if not plan or course_id == prerequisite_id:
        raise invalid("Plan o prerrequisito inválido.")
    ids = set(
        db.scalars(
            select(StudyPlanCourse.id).where(
                StudyPlanCourse.study_plan_id == pid,
                StudyPlanCourse.id.in_([course_id, prerequisite_id]),
            )
        )
    )
    if len(ids) != 2:
        raise invalid("Ambas asignaturas deben pertenecer a la misma malla.")
    if db.get(CoursePrerequisite, (course_id, prerequisite_id)):
        return
    edges = db.execute(
        select(CoursePrerequisite.course_id, CoursePrerequisite.prerequisite_id).where(
            CoursePrerequisite.study_plan_id == pid
        )
    ).all()
    graph: dict[UUID, list[UUID]] = {}
    for parent, child in edges:
        graph.setdefault(parent, []).append(child)
    pending, seen = [prerequisite_id], set()
    while pending:
        node = pending.pop()
        if node == course_id:
            raise invalid("El prerrequisito produciría un ciclo.")
        if node not in seen:
            seen.add(node)
            pending.extend(graph.get(node, []))
    db.execute(
        insert(CoursePrerequisite)
        .values(study_plan_id=pid, course_id=course_id, prerequisite_id=prerequisite_id)
        .on_conflict_do_nothing(index_elements=["course_id", "prerequisite_id"])
    )


def initialize_requirements(db, actor, pid, data):
    plan = db.get(StudyPlan, pid, with_for_update=True)
    if not plan:
        raise invalid("Plan inexistente.")
    language = data.graduation_language_requirement
    if language and plan.graduation_language_requirement not in (None, language):
        raise invalid("Ya existe un requisito de idioma distinto; no se sobrescribe.")
    if language and plan.graduation_language_requirement is None:
        plan.graduation_language_requirement = language
    for edge in data.prerequisites:
        add_prerequisite(db, pid, edge.course_id, edge.prerequisite_id)
    audit(db, actor, plan, "academic_requirements.initialized")
    db.flush()
    return plan
