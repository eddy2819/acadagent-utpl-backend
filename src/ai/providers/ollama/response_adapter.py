"""Normalize Ollama chat responses into common AI contracts."""

import json
from typing import Any, Literal

from pydantic import ValidationError

from src.ai.exceptions import (
    AIConfigurationError,
    OllamaInvalidResponseError,
)
from src.enums import AIProvider
from src.schemas.ai_generation import (
    GenerationPerformance,
    GenerationRequest,
    GenerationResponse,
    GenerationUsage,
)
from src.schemas.ai_ollama_generation import (
    OllamaChatResponse,
)
from src.services.ai.template_service import (
    validate_payload_schema,
)

GenerationStatus = Literal[
    "succeeded",
    "incomplete",
    "blocked",
    "failed",
]


class OllamaInvalidOutputError(OllamaInvalidResponseError):
    code = "ollama_invalid_output"

    def __init__(
        self,
        response: GenerationResponse,
    ):
        super().__init__(
            "Ollama devolvió una salida académica inválida."
        )

        self.response = response

        self.attempts = response.attempts


def reject_non_finite_numbers(
    value: str,
) -> None:
    raise ValueError(
        "La respuesta contiene números no admitidos."
    )


def reject_duplicate_keys(
    pairs: list[tuple[str, Any]],
) -> dict[str, Any]:
    result = {}

    for key, value in pairs:
        if key in result:
            raise ValueError(
                "La respuesta contiene claves duplicadas."
            )

        result[key] = value

    return result


class OllamaResponseAdapter:
    NANOSECONDS_PER_MILLISECOND = 1_000_000

    NANOSECONDS_PER_SECOND = 1_000_000_000

    @staticmethod
    def _validate_response(
        payload: dict[str, Any],
    ) -> OllamaChatResponse:
        try:
            return OllamaChatResponse.model_validate(
                payload
            )

        except ValidationError:
            raise OllamaInvalidResponseError(
                "Ollama devolvió una respuesta incompatible."
            ) from None

    @classmethod
    def _to_milliseconds(
        cls,
        value: int | None,
    ) -> int | None:
        if value is None:
            return None

        return value // cls.NANOSECONDS_PER_MILLISECOND

    @staticmethod
    def _normalize_status(
        response: OllamaChatResponse,
    ) -> GenerationStatus:
        if not response.done:
            return "incomplete"

        reason = (
            response.done_reason or ""
        ).strip().lower()

        if reason in {
            "length",
            "max_tokens",
        }:
            return "incomplete"

        if reason in {
            "blocked",
            "content_filter",
        }:
            return "blocked"

        if reason == "stop":
            return "succeeded"

        return "failed"

    @staticmethod
    def _extract_usage(
        response: OllamaChatResponse,
    ) -> GenerationUsage:
        input_tokens = response.prompt_eval_count

        output_tokens = response.eval_count

        total_tokens = (
            input_tokens + output_tokens
            if (
                input_tokens is not None
                and output_tokens is not None
            )
            else None
        )

        return GenerationUsage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
        )

    @classmethod
    def _extract_performance(
        cls,
        response: OllamaChatResponse,
    ) -> GenerationPerformance:
        tokens_per_second = None

        if (
            response.eval_count is not None
            and response.eval_duration is not None
            and response.eval_duration > 0
        ):
            tokens_per_second = round(
                response.eval_count
                * cls.NANOSECONDS_PER_SECOND
                / response.eval_duration,
                3,
            )

        return GenerationPerformance(
            total_duration_ms=cls._to_milliseconds(
                response.total_duration
            ),

            load_duration_ms=cls._to_milliseconds(
                response.load_duration
            ),

            prompt_eval_duration_ms=cls._to_milliseconds(
                response.prompt_eval_duration
            ),

            generation_duration_ms=cls._to_milliseconds(
                response.eval_duration
            ),

            tokens_per_second=tokens_per_second,
        )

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

            if not isinstance(content, dict):
                raise ValueError(
                    "Se esperaba un objeto JSON."
                )

            if not content:
                raise ValueError(
                    "La respuesta está vacía."
                )

            json.dumps(
                content,
                allow_nan=False,
            )

            validate_payload_schema(
                schema,
                content,
            )

        except (
            AIConfigurationError,
            ValueError,
            TypeError,
            RecursionError,
        ):
            raise OllamaInvalidResponseError(
                "La respuesta de Ollama incumple "
                "el esquema académico."
            ) from None

        return content

    def normalize(
        self,
        *,
        request: GenerationRequest,
        payload: dict[str, Any],
        latency_ms: int,
        attempts: int = 1,
        queue_wait_ms: int = 0,
        retry_wait_ms: int = 0,
    ) -> GenerationResponse:
        response = self._validate_response(
            payload
        )

        usage = self._extract_usage(
            response
        )

        performance = self._extract_performance(
            response
        )

        status = self._normalize_status(
            response
        )

        metadata = {
            "provider": AIProvider.OLLAMA,
            "model": request.model,
            "finish_reason": response.done_reason,
            "usage": usage,
            "performance": performance,
            "latency_ms": latency_ms,
            "attempts": attempts,
            "queue_wait_ms": queue_wait_ms,
            "retry_wait_ms": retry_wait_ms,
        }

        text = None

        content = None

        try:
            if response.model != request.model:
                raise OllamaInvalidResponseError(
                    "El modelo de respuesta no coincide "
                    "con el solicitado."
                )

            if response.message.tool_calls:
                raise OllamaInvalidResponseError(
                    "La extracción documental no admite "
                    "ejecución de herramientas."
                )

            if status == "succeeded":
                generated_text = (
                    response.message.content.strip()
                )

                if not generated_text:
                    raise OllamaInvalidResponseError(
                        "Ollama generó contenido vacío."
                    )

                if request.output_schema is not None:
                    content = self._parse_structured_output(
                        generated_text,
                        request.output_schema,
                    )

                else:
                    text = generated_text

        except OllamaInvalidResponseError:
            failed_response = GenerationResponse(
                status="failed",
                **metadata,
            )

            raise OllamaInvalidOutputError(
                failed_response
            ) from None

        return GenerationResponse(
            status=status,
            text=text,
            content=content,
            **metadata,
        )
