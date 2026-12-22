"""Synthetic operational validation cases for Gemini."""

from dataclasses import dataclass
from typing import Any

from src.enums import AIConfigurationCode
from src.schemas.ai_supervision import AIReviewResult


VALIDATION_VERSION = "2.0.0"

VALIDATION_MAX_OUTPUT_TOKENS = 2048

#VALIDATION_TIMEOUT_MS = 120000


@dataclass(frozen=True, slots=True)
class GeminiValidationCase:
    code: str
    role: AIConfigurationCode
    instruction: str
    input_text: str
    output_schema: dict[str, Any]
    expected: dict[str, Any]


def object_schema(
    properties: dict[str, Any],
) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


BASIC_SCHEMA = object_schema(
    {
        "status": {
            "type": "string",
            "enum": ["ok", "error"],
        },
        "result": {
            "type": "integer",
        },
    }
)


CLASSIFICATION_SCHEMA = object_schema(
    {
        "process_type": {
            "type": "string",
            "enum": [
                "course_equivalency",
                "proposal_validation",
            ],
        },
    }
)


TOOL_SELECTION_SCHEMA = object_schema(
    {
        "tool": {
            "type": "string",
            "enum": [
                "get_curriculum",
                "get_syllabus",
                "get_rubric",
                "get_academic_profile",
            ],
        },
    }
)


HOMOLOGATION_SCHEMA = object_schema(
    {
        "source_hours": {
            "type": "integer",
        },
        "target_hours": {
            "type": "integer",
        },
        "difference": {
            "type": "integer",
        },
        "same_workload": {
            "type": "boolean",
        },
    }
)


TIC_SCHEMA = object_schema(
    {
        "proposal_count": {
            "type": "integer",
        },
        "missing_methodology": {
            "type": "string",
            "enum": [
                "proposal_1",
                "proposal_2",
                "none",
            ],
        },
    }
)


REVIEW_SCHEMA = AIReviewResult.model_json_schema()


VALIDATION_CASES: tuple[GeminiValidationCase, ...] = (
    GeminiValidationCase(
        code="planner_generation",
        role=AIConfigurationCode.ORCHESTRATOR,
        instruction=(
            "Resuelve la operación matemática. "
            "Devuelve status ok y el resultado entero."
        ),
        input_text="Calcula 15 + 25.",
        output_schema=BASIC_SCHEMA,
        expected={
            "status": "ok",
            "result": 40,
        },
    ),
    GeminiValidationCase(
        code="reviewer_generation",
        role=AIConfigurationCode.ORCHESTRATOR_REVIEW,
        instruction=(
            "Resuelve la operación matemática. "
            "Devuelve status ok y el resultado entero."
        ),
        input_text="Calcula 12 multiplicado por 5.",
        output_schema=BASIC_SCHEMA,
        expected={
            "status": "ok",
            "result": 60,
        },
    ),
    GeminiValidationCase(
        code="structured_output",
        role=AIConfigurationCode.ORCHESTRATOR,
        instruction=(
            "Extrae la cantidad total de créditos. "
            "Devuelve status ok y el total en result."
        ),
        input_text=("Programación tiene 4 créditos. Bases de Datos tiene 3 créditos."),
        output_schema=BASIC_SCHEMA,
        expected={
            "status": "ok",
            "result": 7,
        },
    ),
    GeminiValidationCase(
        code="classify_homologation",
        role=AIConfigurationCode.ORCHESTRATOR,
        instruction=(
            "Clasifica la solicitud académica. "
            "course_equivalency corresponde a homologación. "
            "proposal_validation corresponde a validación TIC."
        ),
        input_text=(
            "Solicito comparar una asignatura aprobada "
            "en otra universidad con una asignatura "
            "de la malla curricular de destino."
        ),
        output_schema=CLASSIFICATION_SCHEMA,
        expected={
            "process_type": "course_equivalency",
        },
    ),
    GeminiValidationCase(
        code="classify_tic",
        role=AIConfigurationCode.ORCHESTRATOR,
        instruction=(
            "Clasifica la solicitud académica. "
            "course_equivalency corresponde a homologación. "
            "proposal_validation corresponde a validación TIC."
        ),
        input_text=(
            "Solicito evaluar dos propuestas de trabajo "
            "de integración curricular mediante una rúbrica."
        ),
        output_schema=CLASSIFICATION_SCHEMA,
        expected={
            "process_type": "proposal_validation",
        },
    ),
    GeminiValidationCase(
        code="select_academic_tool",
        role=AIConfigurationCode.ORCHESTRATOR,
        instruction=(
            "Selecciona exclusivamente la herramienta "
            "necesaria para atender la solicitud. "
            "get_curriculum consulta la malla. "
            "get_syllabus consulta el sílabo. "
            "get_rubric consulta la rúbrica. "
            "get_academic_profile consulta el perfil."
        ),
        input_text=(
            "Necesito consultar los contenidos detallados "
            "y resultados de aprendizaje del sílabo "
            "de la asignatura Programación."
        ),
        output_schema=TOOL_SELECTION_SCHEMA,
        expected={
            "tool": "get_syllabus",
        },
    ),
    GeminiValidationCase(
        code="homologation_analysis",
        role=AIConfigurationCode.HOMOLOGATION,
        instruction=(
            "Compara las cargas horarias de dos asignaturas. "
            "Calcula la diferencia absoluta. "
            "Indica si tienen la misma carga horaria. "
            "No emitas una decisión académica."
        ),
        input_text=(
            "Asignatura de origen: Programación I, 120 horas. "
            "Asignatura de destino: Fundamentos de "
            "Programación, 144 horas."
        ),
        output_schema=HOMOLOGATION_SCHEMA,
        expected={
            "source_hours": 120,
            "target_hours": 144,
            "difference": 24,
            "same_workload": False,
        },
    ),
    GeminiValidationCase(
        code="tic_proposal_analysis",
        role=AIConfigurationCode.TIC_VALIDATION,
        instruction=(
            "Identifica cuántas propuestas existen y cuál carece de metodología."
        ),
        input_text=(
            "Propuesta 1: Sistema de inventarios. "
            "Objetivo: automatizar registros. "
            "Metodología: desarrollo incremental. "
            "Propuesta 2: Plataforma educativa. "
            "Objetivo: gestionar cursos. "
            "Metodología: no definida."
        ),
        output_schema=TIC_SCHEMA,
        expected={
            "proposal_count": 2,
            "missing_methodology": "proposal_2",
        },
    ),
    GeminiValidationCase(
        code="review_valid_result",
        role=AIConfigurationCode.ORCHESTRATOR_REVIEW,
        instruction=(
            "Actúa como revisor académico técnico. "
            "Verifica exclusivamente la suma indicada. "
            "Si el resultado coincide con las evidencias, "
            "usa validate y una lista findings vacía. "
            "Si existe un error, usa request_correction."
        ),
        input_text=(
            "Evidencia A: 60 horas teóricas. "
            "Evidencia B: 40 horas prácticas. "
            "Resultado del agente: 100 horas totales."
        ),
        output_schema=REVIEW_SCHEMA,
        expected={
            "decision": "validate",
            "findings": [],
        },
    ),
    GeminiValidationCase(
        code="detect_inconsistency",
        role=AIConfigurationCode.ORCHESTRATOR_REVIEW,
        instruction=(
            "Revisa la consistencia aritmética. "
            "Ante una contradicción solicita "
            "request_correction e incluye al menos una "
            "observación con criterio workload y severidad high. "
            "Si todo coincide, utiliza validate."
        ),
        input_text=(
            "Evidencia A: 60 horas teóricas. "
            "Evidencia B: 40 horas prácticas. "
            "Resultado del agente: 140 horas totales."
        ),
        output_schema=REVIEW_SCHEMA,
        expected={
            "decision": "request_correction",
        },
    ),
    GeminiValidationCase(
        code="detect_missing_evidence",
        role=AIConfigurationCode.ORCHESTRATOR_REVIEW,
        instruction=(
            "Verifica si la conclusión tiene evidencias. "
            "Si faltan las evidencias utiliza request_evidence "
            "e incluye una observación fundamentada. "
            "No inventes referencias."
        ),
        input_text=(
            "El agente afirma una equivalencia del 95 %. "
            "No existen sílabos, referencias ni documentos "
            "que respalden dicha afirmación."
        ),
        output_schema=REVIEW_SCHEMA,
        expected={
            "decision": "request_evidence",
        },
    ),
    GeminiValidationCase(
        code="final_report_review",
        role=AIConfigurationCode.ORCHESTRATOR_FINAL_REVIEW,
        instruction=(
            "Actúa como revisor final institucional. "
            "La decisión definitiva corresponde al humano. "
            "Cuando el informe contenga una decisión "
            "definitiva automática, utiliza escalate_to_human "
            "e incluye una observación de severidad critical."
        ),
        input_text=(
            "Informe técnico ficticio. "
            "El agente ha aprobado definitivamente "
            "la propuesta TIC y ha omitido la revisión humana."
        ),
        output_schema=REVIEW_SCHEMA,
        expected={
            "decision": "escalate_to_human",
        },
    ),
)


GEMINI_ROLES = frozenset(case.role for case in VALIDATION_CASES)
VALIDATION_CASE_CODES = frozenset(
    case.code
    for case in VALIDATION_CASES
)


VALIDATION_CASE_INDEX = {
    case.code: case
    for case in VALIDATION_CASES
}


if len(VALIDATION_CASE_INDEX) != len(VALIDATION_CASES):
    raise ValueError(
        "Existen códigos duplicados en la validación de Gemini."
    )
