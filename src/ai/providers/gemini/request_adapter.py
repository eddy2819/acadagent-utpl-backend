"""Transform internal generation requests into Gemini API requests."""

from typing import Any

from src.ai.exceptions import AIConfigurationError
from src.ai.providers.gemini.schema_adapter import (
    GeminiSchemaAdapter,
)
from src.enums import AIProvider
from src.schemas.ai_generation import GenerationRequest


class GeminiRequestAdapter:
    def __init__(
        self,
        schema_adapter: GeminiSchemaAdapter | None = None,
    ):
        self.schema_adapter = (
            schema_adapter or GeminiSchemaAdapter()
        )

    def build(
        self,
        request: GenerationRequest,
    ) -> dict[str, Any]:
        self._validate_request(request)

        generation_config = self._generation_config(
            request
        )

        payload: dict[str, Any] = {
            "model": request.model,
            "input": request.input_text,
            "system_instruction": request.system_instruction,
            "generation_config": generation_config,
            "store": False,
            "automatic_continuation": False,
        }

        if request.output_schema is not None:
            payload["response_format"] = (
                self.schema_adapter.build_response_format(
                    request.output_schema
                )
            )

        return payload

    @staticmethod
    def _validate_request(
        request: GenerationRequest,
    ) -> None:
        if request.provider != AIProvider.GOOGLE:
            raise AIConfigurationError(
                "La solicitud pertenece a otro proveedor."
            )

        if not request.model.strip():
            raise AIConfigurationError(
                "Se requiere un modelo Gemini."
            )

        if not request.system_instruction.strip():
            raise AIConfigurationError(
                "La instrucción del sistema está vacía."
            )

        if not request.input_text.strip():
            raise AIConfigurationError(
                "La entrada del modelo está vacía."
            )

    @staticmethod
    def _generation_config(
        request: GenerationRequest,
    ) -> dict[str, Any]:
        configuration: dict[str, Any] = {
            "max_output_tokens": request.max_output_tokens,
        }

        if request.temperature is not None:
            configuration["temperature"] = (
                request.temperature
            )

        return configuration
