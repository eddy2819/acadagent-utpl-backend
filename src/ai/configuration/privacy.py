"""Privacy boundaries for academic AI processing."""

from types import MappingProxyType
from typing import Mapping

from src.enums import (
    AIAllowedField,
    AIPolicyCode,
    AIProcessType,
)


POLICY_CODES: Mapping[
    AIProcessType,
    AIPolicyCode,
] = MappingProxyType(
    {
        AIProcessType.COURSE_EQUIVALENCY: (
            AIPolicyCode.COURSE_EQUIVALENCY
        ),

        AIProcessType.PROPOSAL_VALIDATION: (
            AIPolicyCode.PROPOSAL_VALIDATION
        ),
    }
)


PROCESS_FIELDS: Mapping[
    AIProcessType,
    frozenset[AIAllowedField],
] = MappingProxyType(
    {
        AIProcessType.COURSE_EQUIVALENCY: frozenset(
            {
                AIAllowedField.SOURCE_SYLLABUS,
                AIAllowedField.TARGET_SYLLABUS,
                AIAllowedField.LEARNING_OUTCOMES,
                AIAllowedField.COMPETENCIES,
                AIAllowedField.ACADEMIC_EVIDENCE,
                AIAllowedField.PRIMARY_CURRICULUM,
                AIAllowedField.RUBRIC,
                AIAllowedField.INSTITUTIONAL_RULES,
                AIAllowedField.LIMITATIONS,
                AIAllowedField.EVALUATION_RESULTS,
            }
        ),

        AIProcessType.PROPOSAL_VALIDATION: frozenset(
            {
                AIAllowedField.PROPOSAL,
                AIAllowedField.PROPOSALS,
                AIAllowedField.ACADEMIC_PROFILE,
                AIAllowedField.PRIMARY_CURRICULUM,
                AIAllowedField.REFERENCE_CURRICULA,
                AIAllowedField.LEARNING_OUTCOMES,
                AIAllowedField.COMPETENCIES,
                AIAllowedField.ACADEMIC_EVIDENCE,
                AIAllowedField.RUBRIC,
                AIAllowedField.INSTITUTIONAL_RULES,
                AIAllowedField.PRELIMINARY_ANALYSIS,
                AIAllowedField.LIMITATIONS,
                AIAllowedField.EVALUATION_RESULTS,
            }
        ),
    }
)


RESTRICTED_FIELDS = frozenset(
    {
        "password",
        "password_hash",
        "secret",
        "api_key",
        "authorization",
        "access_token",
        "refresh_token",

        "email",
        "phone",
        "address",
        "national_id",
        "identification_number",
        "cedula",
        "full_name",
        "first_name",
        "last_name",

        "student_id",
        "user_id",
        "student_name",

        "restricted_answers",
        "gender",
        "residence",
        "project_location",
        "additional_comments",

        "encrypted_data",
        "ciphertext",
        "private_key",
        "encryption_key",
    }
)


PRIVACY_FILTER_VERSION = "1.0.0"


INTERNAL_IDENTIFIER_FIELDS = frozenset(
    {
        "id",
        "uuid",
        "student_id",
        "user_id",
        "execution_id",
        "proposal_id",
        "document_id",
        "course_id",
        "review_id",
        "academic_source_id",
        "study_plan_id",
        "fragment_id",
        "content_sha256",
        "created_by",
        "updated_by",
        "created_at",
        "updated_at",
    }
)


PERSONAL_DATA_FIELDS = frozenset(
    {
        "student_name",
        "student_email",
        "student_phone",
        "student_code",
        "student_address",
        "student_identification",
        "author_name",
        "author_email",
        "author_phone",
        "tutor_name",
        "director_name",
        "reviewer_name",
        "nombres",
        "apellidos",
        "nombre_completo",
        "nombre_estudiante",
        "correo",
        "correo_electronico",
        "telefono",
        "celular",
        "direccion",
        "cedula",
        "identificacion",
        "pasaporte",
        "fecha_nacimiento",
        "matricula",
    }
)


REMOVABLE_FIELDS = (
    RESTRICTED_FIELDS
    | INTERNAL_IDENTIFIER_FIELDS
    | PERSONAL_DATA_FIELDS
)


MAX_PRIVACY_DEPTH = 15

MAX_PRIVACY_ITEMS = 20_000

MAX_PRIVACY_TEXT_LENGTH = 500_000
