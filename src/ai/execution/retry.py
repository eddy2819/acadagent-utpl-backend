"""Bounded retry execution with exponential backoff and jitter."""

import asyncio
import random

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from time import perf_counter
from typing import Generic, TypeVar

from src.ai.exceptions import (
    AIExecutionDeadlineError,
    AIProviderError,
)


T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class RetryResult(Generic[T]):
    value: T

    attempts: int

    retry_wait_ms: int


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    max_retries: int = 2

    initial_delay_seconds: float = 1.0

    max_delay_seconds: float = 15.0

    multiplier: float = 2.0

    def __post_init__(self):
        if not 0 <= self.max_retries <= 10:
            raise ValueError(
                "Número de reintentos inválido."
            )

        if self.initial_delay_seconds <= 0:
            raise ValueError(
                "El tiempo inicial debe ser positivo."
            )

        if self.max_delay_seconds < self.initial_delay_seconds:
            raise ValueError(
                "El tiempo máximo debe ser igual o mayor "
                "que el tiempo inicial."
            )

        if self.multiplier < 1:
            raise ValueError(
                "El multiplicador debe ser mayor o igual a uno."
            )

    def calculate_delay(
        self,
        attempt: int,
        error: AIProviderError,
    ) -> float:
        exponential = (
            self.initial_delay_seconds
            * self.multiplier ** (attempt - 1)
        )

        maximum = min(
            exponential,
            self.max_delay_seconds,
        )

        delay = random.uniform(
            maximum / 2,
            maximum,
        )

        if error.retry_after_seconds is not None:
            delay = max(
                delay,
                error.retry_after_seconds,
            )

        return delay


class RetryExecutor:
    def __init__(
        self,
        policy: RetryPolicy,
    ):
        self.policy = policy

    async def execute(
        self,
        operation: Callable[[], Awaitable[T]],
        *,
        deadline: float,
    ) -> RetryResult[T]:
        attempts = 0

        retry_wait_ms = 0

        while True:
            if asyncio.get_running_loop().time() >= deadline:
                raise AIExecutionDeadlineError(
                    "Se agotó el tiempo total de ejecución."
                )

            attempts += 1

            try:
                result = await operation()

                return RetryResult(
                    value=result,
                    attempts=attempts,
                    retry_wait_ms=retry_wait_ms,
                )

            except AIProviderError as error:
                error.attempts = attempts

                if not error.retryable:
                    raise

                if attempts > self.policy.max_retries:
                    raise

                delay = self.policy.calculate_delay(
                    attempts,
                    error,
                )

                remaining = (
                    deadline
                    - asyncio.get_running_loop().time()
                )

                if delay >= remaining:
                    raise

                started = perf_counter()

                await asyncio.sleep(delay)

                retry_wait_ms += int(
                    (perf_counter() - started) * 1000
                )
