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
