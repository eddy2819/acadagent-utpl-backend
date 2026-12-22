"""Gemini implementation of the generative provider contract."""

import asyncio

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from time import perf_counter
from typing import Generic, TypeVar

from src.ai.configuration.settings import AISettings
from src.ai.exceptions import (
    AIConfigurationError,
    AIExecutionDeadlineError,
)
from src.ai.execution.concurrency import (
    AIConcurrencyController,
)
from src.ai.execution.retry import (
    RetryExecutor,
    RetryPolicy,
)
from src.ai.providers.gemini.response_adapter import (
    GeminiResponseAdapter,
)
from src.ai.providers.gemini.schema_adapter import (
    GeminiSchemaAdapter,
)
from src.enums import AIProvider
from src.integrations.gemini_client import GeminiClient
from src.schemas.ai_generation import (
    GenerationRequest,
    GenerationResponse,
)
from src.ai.exceptions import AIProviderResponseError

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class ProviderExecutionResult(Generic[T]):
    value: T

    attempts: int

    latency_ms: int

    queue_wait_ms: int

    retry_wait_ms: int

class GeminiInvalidOutputError(AIProviderResponseError):
    code = "gemini_invalid_output"

    def __init__(
        self,
        response: GenerationResponse,
    ):
        super().__init__(
            "Gemini devolvió una respuesta inválida."
        )

        self.response = response

        self.attempts = response.attempts

class GeminiProvider:
    def __init__(
        self,
        *,
        client: GeminiClient,
        settings: AISettings,
        concurrency: AIConcurrencyController,
    ):
        self._client = client

        self._settings = settings

        self._concurrency = concurrency

        self._schema_adapter = GeminiSchemaAdapter()

        self._response_adapter = GeminiResponseAdapter()

    @property
    def provider(self) -> AIProvider:
        return AIProvider.GOOGLE

    def _retry_policy(
        self,
        request: GenerationRequest,
    ) -> RetryPolicy:
        return RetryPolicy(
            max_retries=min(
                request.max_retries,
                self._settings.ai_max_retries,
            ),

            initial_delay_seconds=(
                self._settings.ai_retry_initial_delay_ms
                / 1000
            ),

            max_delay_seconds=(
                self._settings.ai_retry_max_delay_ms
                / 1000
            ),

            multiplier=(
                self._settings.ai_retry_multiplier
            ),
        )

    async def _execute(
        self,
        request: GenerationRequest,
        operation: Callable[[], Awaitable[T]],
    ) -> ProviderExecutionResult[T]:
        if request.provider != self.provider:
            raise AIConfigurationError(
                "La solicitud no corresponde a Gemini."
            )

        started = perf_counter()

        loop = asyncio.get_running_loop()

        deadline = (
            loop.time()
            + self._settings.ai_execution_timeout_ms / 1000
        )

        queue_wait_ms = 0

        retry_executor = RetryExecutor(
            self._retry_policy(request)
        )

        async def controlled_operation() -> T:
            nonlocal queue_wait_ms

            async with self._concurrency.acquire() as wait_ms:
                queue_wait_ms += wait_ms

                return await operation()

        try:
            async with asyncio.timeout_at(deadline):
                result = await retry_executor.execute(
                    controlled_operation,
                    deadline=deadline,
                )

        except TimeoutError:
            raise AIExecutionDeadlineError(
                "La ejecución superó el tiempo total permitido."
            ) from None

        latency_ms = int(
            (perf_counter() - started) * 1000
        )

        return ProviderExecutionResult(
            value=result.value,
            attempts=result.attempts,
            latency_ms=latency_ms,
            queue_wait_ms=queue_wait_ms,
            retry_wait_ms=result.retry_wait_ms,
        )

    async def generate(
        self,
        request: GenerationRequest,
    ) -> GenerationResponse:
        if request.output_schema is not None:
            return await self.generate_structured(
                request
            )

        return await self._generate(
            request,
            response_format=None,
        )

    async def generate_structured(
        self,
        request: GenerationRequest,
    ) -> GenerationResponse:
        if request.output_schema is None:
            raise AIConfigurationError(
                "La generación estructurada requiere "
                "un esquema de salida."
            )

        response_format = (
            self._schema_adapter.build_response_format(
                request.output_schema
            )
        )

        return await self._generate(
            request,
            response_format=response_format,
        )

    async def _generate(
        self,
        request: GenerationRequest,
        *,
        response_format: dict | None,
    ) -> GenerationResponse:
        async def operation():
            return await self._client.create_interaction(
                request,
                response_format=response_format,
            )

        result = await self._execute(
            request,
            operation,
        )

        try:
            response = self._response_adapter.normalize(
                request=request,
                interaction=result.value,
                latency_ms=result.latency_ms,
            )

        except AIProviderResponseError:
            usage = self._response_adapter.extract_usage(
                result.value
            )

            failed_response = GenerationResponse(
                provider=self.provider,
                model=request.model,
                status="failed",
                usage=usage,
                latency_ms=result.latency_ms,
                attempts=result.attempts,
                queue_wait_ms=result.queue_wait_ms,
                retry_wait_ms=result.retry_wait_ms,
            )

            raise GeminiInvalidOutputError(
                failed_response
            ) from None

        return response.model_copy(
            update={
                "attempts": result.attempts,
                "queue_wait_ms": result.queue_wait_ms,
                "retry_wait_ms": result.retry_wait_ms,
            }
        )

    async def count_tokens(
        self,
        request: GenerationRequest,
    ) -> int:
        async def operation() -> int:
            return await self._client.count_tokens(
                request
            )

        result = await self._execute(
            request,
            operation,
        )

        return result.value

    async def aclose(self) -> None:
        await self._client.aclose()
