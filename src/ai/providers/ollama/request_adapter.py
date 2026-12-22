"""Convert authorized generation requests into Ollama chat requests."""

from src.ai.configuration.settings import AISettings
from src.ai.exceptions import (
    AIConfigurationError,
    OllamaContextError,
    OllamaInvalidRequestError,
)
from src.ai.providers.ollama.schema_adapter import (
    OllamaSchemaAdapter,
)
from src.enums import AIProvider
from src.schemas.ai_generation import GenerationRequest
from src.schemas.ai_ollama_generation import (
    OllamaChatMessage,
    OllamaChatRequest,
    OllamaGenerationOptions,
)


class OllamaRequestAdapter:
    MESSAGE_OVERHEAD = 128

    def __init__(
        self,
        settings: AISettings,
    ):
        self._settings = settings

        self._schema_adapter = OllamaSchemaAdapter()

    def validate_request(
        self,
        request: GenerationRequest,
    ) -> None:
        if request.provider != AIProvider.OLLAMA:
            raise AIConfigurationError(
                "La solicitud no corresponde a Ollama."
            )

        if request.model != self._settings.ollama_chat_model:
            raise AIConfigurationError(
                "El modelo generativo local "
                "no corresponde al modelo autorizado."
            )

        if request.model == self._settings.ollama_embedding_model:
            raise AIConfigurationError(
                "El modelo de embeddings no admite "
                "generaciÃ³n de texto."
            )

        if not request.system_instruction.strip():
            raise OllamaInvalidRequestError(
                "La instrucciÃ³n del sistema estÃ¡ vacÃ­a."
            )

        if not request.input_text.strip():
            raise OllamaInvalidRequestError(
                "El contenido acadÃ©mico estÃ¡ vacÃ­o."
            )

    def estimate_input_tokens(
        self,
        request: GenerationRequest,
    ) -> int:
        system_bytes = len(
            request.system_instruction.encode(
                "utf-8"
            )
        )

        input_bytes = len(
            request.input_text.encode(
                "utf-8"
            )
        )

        return (
            system_bytes
            + input_bytes
            + self.MESSAGE_OVERHEAD
        )

    def input_budget(self, instruction: str, output_limit: int) -> int:
        """Bytes available for the complete serialized user message."""
        reserved = min(output_limit, self._settings.ai_document_max_output_tokens)
        limit = min(self._settings.ollama_max_input_tokens, self._settings.ollama_num_ctx - reserved)
        return limit - len(instruction.encode("utf-8")) - self.MESSAGE_OVERHEAD

    def _resolve_output_limit(
        self,
        request: GenerationRequest,
    ) -> int:
        return min(
            request.max_output_tokens,
            self._settings.ai_document_max_output_tokens,
        )

    def _validate_context_budget(
        self,
        *,
        request: GenerationRequest,
        output_limit: int,
    ) -> None:
        available_input = self.input_budget(request.system_instruction, output_limit)
        estimated_input = len(request.input_text.encode("utf-8"))

        if available_input <= 0:
            raise AIConfigurationError(
                "La configuraciÃ³n de Ollama no reserva "
                "espacio para el contenido de entrada."
            )

        if estimated_input > available_input:
            raise OllamaContextError(
                "El documento excede el presupuesto "
                "de contexto. Debe fragmentarse."
            )

    def _build_options(
        self,
        request: GenerationRequest,
        *,
        output_limit: int,
    ) -> OllamaGenerationOptions:
        temperature = (
            request.temperature
            if request.temperature is not None
            else self._settings.ollama_temperature
        )

        return OllamaGenerationOptions(
            temperature=temperature,
            num_ctx=self._settings.ollama_num_ctx,
            num_predict=output_limit,
        )

    def build(
        self,
        request: GenerationRequest,
    ) -> OllamaChatRequest:
        self.validate_request(
            request
        )

        output_limit = self._resolve_output_limit(
            request
        )

        self._validate_context_budget(
            request=request,
            output_limit=output_limit,
        )

        output_format = (
            self._schema_adapter.build(
                request.output_schema
            )
            if request.output_schema is not None
            else None
        )

        messages = (
            OllamaChatMessage(
                role="system",
                content=request.system_instruction,
            ),

            OllamaChatMessage(
                role="user",
                content=request.input_text,
            ),
        )

        return OllamaChatRequest(
            model=request.model,
            messages=messages,
            options=self._build_options(
                request,
                output_limit=output_limit,
            ),
            format=output_format,
            stream=False,
            think=self._settings.ollama_think,
            truncate=False,
            shift=False,
            keep_alive=self._settings.ollama_keep_alive,
        )
