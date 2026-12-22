"""Normalize Gemini Interactions API responses."""

import json

from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from src.ai.exceptions import (
    AIConfigurationError,
    AIProviderResponseError,
)
from src.enums import AIProvider
from src.schemas.ai_generation import (
    GenerationRequest,
    GenerationResponse,
    GenerationUsage,
)
from src.services.ai.template_service import (
    validate_payload_schema,
)


def read_value(
    source: Any,
    field: str,
    default: Any = None,
) -> Any:
    if source is None:
        return default

    if isinstance(source, Mapping):
        return source.get(field, default)

    return getattr(source, field, default)


def reject_non_finite_numbers(
    value: str,
) -> None:
    raise ValueError(
        "Se recibió un número JSON no admitido."
    )


def reject_duplicate_keys(
    pairs: list[tuple[str, Any]],
) -> dict[str, Any]:
    result = {}

    for key, value in pairs:
        if key in result:
            raise ValueError(
                "La respuesta contiene campos duplicados."
            )

        result[key] = value

    return result


class GeminiResponseAdapter:
    INCOMPLETE_STATES = frozenset(
        {
            "incomplete",
            "requires_continuation",
            "requires_action",
            "budget_exceeded",
            "in_progress",
            "queued",
            "idle",
        }
    )

    BLOCKED_CODES = frozenset(
        {
            "safety",
            "blocked",
            "content_filter",
            "prohibited_content",
            "safety_blocked",
        }
    )

    def normalize(
        self,
        *,
        request: GenerationRequest,
        interaction: Any,
        latency_ms: int,
    ) -> GenerationResponse:
        if interaction is None:
            raise AIProviderResponseError(
                "Gemini devolvió una respuesta vacía."
            )

        raw_status = read_value(
            interaction,
            "status",
        )

        status = self._normalize_status(
            raw_status,
            interaction,
        )

        usage = self._extract_usage(
            interaction
        )

        response_id = read_value(
            interaction,
            "id",
        )

        model_version = read_value(
            interaction,
            "model_version",
        )

        text = None
        content = None

        if status == "succeeded":
            text = self._extract_text(
                interaction
            )

            if request.output_schema is not None:
                content = self._parse_structured_output(
                    text,
                    request.output_schema,
                )

                # Evita duplicar la respuesta JSON y su texto.
                text = None

        return GenerationResponse(
            provider=AIProvider.GOOGLE,

            model=request.model,

            model_version=(
                str(model_version)
                if model_version
                else None
            ),

            provider_request_id=(
                str(response_id)
                if response_id
                else None
            ),

            # pyrefly: ignore[bad-argument-type]
            status=status,

            finish_reason=(
                str(raw_status)
                if raw_status
                else None
            ),

            text=text,

            content=content,

            usage=usage,

            latency_ms=latency_ms,
        )

    def _normalize_status(
        self,
        raw_status: Any,
        interaction: Any,
    ) -> str:
        status = str(raw_status or "").lower()

        errors = read_value(
            interaction,
            "errors",
        ) or []

        for error in errors:
            code = str(
                read_value(error, "code", "")
            ).lower()

            if code in self.BLOCKED_CODES:
                return "blocked"

        if status == "completed" and not errors:
            return "succeeded"

        if status in self.INCOMPLETE_STATES:
            return "incomplete"

        if status == "blocked":
            return "blocked"

        return "failed"

    @staticmethod
    def _extract_text(
        interaction: Any,
    ) -> str:
        text = read_value(
            interaction,
            "output_text",
        )

        if not isinstance(text, str) or not text.strip():
            raise AIProviderResponseError(
                "Gemini no devolvió contenido textual válido."
            )

        return text.strip()

    @staticmethod
    def _parse_structured_output(
        text: str,
        schema: dict,
    ) -> dict:
        try:
            content = json.loads(
                text,
                parse_constant=reject_non_finite_numbers,
                object_pairs_hook=reject_duplicate_keys,
            )

        except (ValueError, RecursionError):
            raise AIProviderResponseError(
                "Gemini devolvió un JSON inválido."
            ) from None

        if not isinstance(content, dict):
            raise AIProviderResponseError(
                "La respuesta debe contener un objeto JSON."
            )

        try:
            validate_payload_schema(
                schema,
                content,
            )

            json.dumps(
                content,
                allow_nan=False,
            )

        except (AIConfigurationError, ValueError, RecursionError):
            raise AIProviderResponseError(
                "La respuesta incumple el esquema de salida."
            ) from None

        return content

    @staticmethod
    def _extract_usage(
        interaction: Any,
    ) -> GenerationUsage:
        usage = read_value(
            interaction,
            "usage",
        )

        if usage is None:
            return GenerationUsage()

        try:
            return GenerationUsage(
                input_tokens=read_value(
                    usage,
                    "total_input_tokens",
                ),

                output_tokens=read_value(
                    usage,
                    "total_output_tokens",
                ),

                total_tokens=read_value(
                    usage,
                    "total_tokens",
                ),

                reasoning_tokens=read_value(
                    usage,
                    "total_thought_tokens",
                ),

                cached_tokens=read_value(
                    usage,
                    "total_cached_tokens",
                ),
            )

        except ValidationError:
            raise AIProviderResponseError(
                "Gemini devolvió métricas de consumo inválidas."
            ) from None
