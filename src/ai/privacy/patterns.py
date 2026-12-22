"""Sensitive information detection patterns."""

import re

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SensitivePattern:
    code: str

    expression: re.Pattern[str]

    replacement: str


SENSITIVE_PATTERNS: tuple[SensitivePattern, ...] = (
    SensitivePattern(
        code="email",
        expression=re.compile(
            r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
            re.IGNORECASE,
        ),
        replacement="[CORREO_OMITIDO]",
    ),

    SensitivePattern(
        code="google_api_key",
        expression=re.compile(
            r"\bAIza[0-9A-Za-z_-]{35}\b"
        ),
        replacement="[CREDENCIAL_OMITIDA]",
    ),

    SensitivePattern(
        code="bearer_token",
        expression=re.compile(
            r"\bBearer\s+[A-Za-z0-9._~+/=-]+",
            re.IGNORECASE,
        ),
        replacement="[TOKEN_OMITIDO]",
    ),

    SensitivePattern(
        code="uuid",
        expression=re.compile(
            r"\b[0-9a-f]{8}-"
            r"[0-9a-f]{4}-"
            r"[0-9a-f]{4}-"
            r"[0-9a-f]{4}-"
            r"[0-9a-f]{12}\b",
            re.IGNORECASE,
        ),
        replacement="[IDENTIFICADOR_OMITIDO]",
    ),

    SensitivePattern(
        code="ecuador_mobile",
        expression=re.compile(
            r"(?<!\d)(?:\+593|0)[ -]?9"
            r"(?:[ -]?\d){8}(?!\d)"
        ),
        replacement="[TELEFONO_OMITIDO]",
    ),

    SensitivePattern(
        code="national_identification",
        expression=re.compile(
            r"(?<!\d)\d{10}(?:\d{3})?(?!\d)"
        ),
        replacement="[IDENTIFICACION_OMITIDA]",
    ),
)


def redact_sensitive_text(
    value: str,
) -> str:
    result = value

    for pattern in SENSITIVE_PATTERNS:
        result = pattern.expression.sub(
            pattern.replacement,
            result,
        )

    return result
