"""Bounded Ollama operations sharing one local concurrency budget."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from src.ai.configuration.settings import AISettings
from src.ai.exceptions import AIExecutionDeadlineError
from src.ai.execution.concurrency import AIConcurrencyController
from src.ai.execution.retry import RetryExecutor, RetryPolicy


@dataclass(frozen=True, slots=True)
class LocalResult:
    payload: dict[str, Any]
    attempts: int
    queue_wait_ms: int
    retry_wait_ms: int


class OllamaExecutor:
    def __init__(self, settings: AISettings, concurrency: AIConcurrencyController):
        self._settings = settings
        self._concurrency = concurrency

    async def run(
        self,
        operation: Callable[[], Awaitable[dict[str, Any]]],
        *,
        verify: Callable[[], Awaitable[None]],
        max_retries: int,
    ) -> LocalResult:
        settings = self._settings
        retry = RetryExecutor(
            RetryPolicy(
                max_retries=min(max_retries, settings.ai_max_retries),
                initial_delay_seconds=settings.ai_retry_initial_delay_ms / 1000,
                max_delay_seconds=settings.ai_retry_max_delay_ms / 1000,
                multiplier=settings.ai_retry_multiplier,
            )
        )
        deadline = (
            asyncio.get_running_loop().time() + settings.ai_execution_timeout_ms / 1000
        )
        queue_ms = 0
        attempts = 0
        verified = False

        async def controlled():
            nonlocal queue_ms, attempts, verified
            attempts += 1
            async with self._concurrency.acquire() as wait_ms:
                queue_ms += wait_ms
                if settings.ollama_verify_models and not verified:
                    await verify()
                    verified = True
                return await operation()

        try:
            async with asyncio.timeout_at(deadline):
                result = await retry.execute(controlled, deadline=deadline)
        except TimeoutError:
            error = AIExecutionDeadlineError("Se agotó el plazo total de Ollama.")
            error.attempts = max(1, attempts)
            raise error from None
        return LocalResult(
            result.value, result.attempts, queue_ms, result.retry_wait_ms
        )
