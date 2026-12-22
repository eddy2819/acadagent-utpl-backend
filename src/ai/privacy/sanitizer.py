"""Recursive privacy filter for academic AI inputs."""

import math
import unicodedata
from dataclasses import dataclass
from uuid import UUID

from src.ai.configuration.privacy import (
    MAX_PRIVACY_DEPTH,
    MAX_PRIVACY_ITEMS,
    MAX_PRIVACY_TEXT_LENGTH,
    PRIVACY_FILTER_VERSION,
    PROCESS_FIELDS,
    REMOVABLE_FIELDS,
)
from src.ai.exceptions import AIPolicyViolationError
from src.ai.privacy.approval import ContentApproval
from src.ai.privacy.patterns import redact_sensitive_text
from src.enums import (
    AIAllowedField,
    AIProcessType,
)
from src.schemas.ai_privacy import AISanitizedPayload
from src.services.ai.policy_service import (
    normalize_field_name,
    reject_restricted_fields,
)


@dataclass(slots=True)
class PrivacyBudget:
    items: int = 0

    characters: int = 0

    def consume(
        self,
        characters: int = 0,
    ) -> None:
        self.items += 1

        self.characters += characters

        if self.items > MAX_PRIVACY_ITEMS:
            raise AIPolicyViolationError(
                "El contexto excede el límite de elementos."
            )

        if self.characters > MAX_PRIVACY_TEXT_LENGTH:
            raise AIPolicyViolationError(
                "El contexto excede el límite de caracteres."
            )


class AcademicPrivacyFilter:
    version = PRIVACY_FILTER_VERSION

    def __init__(
        self,
        approval: ContentApproval,
    ):
        self._approval = approval

    def sanitize(
        self,
        *,
        process_type: AIProcessType,
        fields: dict,
        filter_version: str,
        policy_id: UUID | None = None,
    ) -> AISanitizedPayload:
        if filter_version != self.version:
            raise AIPolicyViolationError(
                "La versión del filtro de privacidad "
                "no coincide con la política."
            )

        sanitized = self.prepare_for_review(
            process_type=process_type,
            fields=fields,
        )

        approved = self._approval.is_approved(
            process_type=process_type,
            filter_version=filter_version,
            fields=sanitized,
            policy_id=policy_id,
        )

        if not approved:
            raise AIPolicyViolationError(
                "El contexto académico requiere "
                "aprobación de privacidad."
            )

        return AISanitizedPayload(
            filter_version=self.version,
            fields=sanitized,
        )

    def prepare_for_review(
        self,
        *,
        process_type: AIProcessType,
        fields: dict,
    ) -> dict:
        if not isinstance(fields, dict) or not fields:
            raise AIPolicyViolationError(
                "El contexto académico está vacío."
            )

        try:
            requested_fields = frozenset(
                AIAllowedField(key)
                for key in fields
            )

        except (TypeError, ValueError):
            raise AIPolicyViolationError(
                "El contexto contiene campos desconocidos."
            ) from None

        if not requested_fields.issubset(
            PROCESS_FIELDS[process_type]
        ):
            raise AIPolicyViolationError(
                "El proceso no admite los campos recibidos."
            )

        budget = PrivacyBudget()

        result = self._sanitize_value(
            fields,
            depth=0,
            budget=budget,
        )

        if not isinstance(result, dict):
            raise AIPolicyViolationError(
                "El contexto anonimizado es inválido."
            )

        if set(result) != set(fields):
            raise AIPolicyViolationError(
                "La anonimización alteró los campos principales."
            )

        reject_restricted_fields(result)

        return result

    def _sanitize_value(
        self,
        value: object,
        *,
        depth: int,
        budget: PrivacyBudget,
    ) -> object:
        if depth > MAX_PRIVACY_DEPTH:
            raise AIPolicyViolationError(
                "El contexto excede la profundidad permitida."
            )

        budget.consume()

        if value is None or isinstance(value, bool):
            return value

        if isinstance(value, int):
            if abs(value) >= 1_000_000_000:
                raise AIPolicyViolationError(
                    "Se detectó un posible identificador numérico."
                )

            return value

        if isinstance(value, float):
            if not math.isfinite(value):
                raise AIPolicyViolationError(
                    "El contexto contiene números inválidos."
                )

            return value

        if isinstance(value, str):
            budget.consume(len(value))

            normalized = unicodedata.normalize(
                "NFKC",
                value,
            )

            return redact_sensitive_text(normalized)

        if isinstance(value, dict):
            return self._sanitize_mapping(
                value,
                depth=depth,
                budget=budget,
            )

        if isinstance(value, (list, tuple)):
            return [
                self._sanitize_value(
                    item,
                    depth=depth + 1,
                    budget=budget,
                )
                for item in value
            ]

        raise AIPolicyViolationError(
            "El contexto contiene un tipo de dato incompatible."
        )

    def _sanitize_mapping(
        self,
        value: dict,
        *,
        depth: int,
        budget: PrivacyBudget,
    ) -> dict:
        result = {}

        normalized_keys = set()

        for key, item in value.items():
            if not isinstance(key, str):
                raise AIPolicyViolationError(
                    "Las claves del contexto deben ser texto."
                )

            budget.consume(len(key))

            normalized = normalize_field_name(key)

            if not normalized:
                raise AIPolicyViolationError(
                    "El contexto contiene una clave inválida."
                )

            if normalized in normalized_keys:
                raise AIPolicyViolationError(
                    "El contexto contiene claves ambiguas."
                )

            normalized_keys.add(normalized)

            if normalized in REMOVABLE_FIELDS:
                continue

            if normalized.endswith("_id"):
                continue

            if redact_sensitive_text(key) != key:
                raise AIPolicyViolationError(
                    "Se detectó información sensible en una clave."
                )

            result[key] = self._sanitize_value(
                item,
                depth=depth + 1,
                budget=budget,
            )

        return result
