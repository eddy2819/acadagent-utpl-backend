"""Process-local concurrency control for AI requests."""

import asyncio

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from time import perf_counter

from src.ai.exceptions import AIConcurrencyTimeoutError


class AIConcurrencyController:
    def __init__(
        self,
        *,
        max_concurrent_requests: int,
        queue_timeout_ms: int,
    ):
        if max_concurrent_requests < 1:
            raise ValueError(
                "La concurrencia debe ser positiva."
            )

        if queue_timeout_ms < 1:
            raise ValueError(
                "El tiempo de espera debe ser positivo."
            )

        self._limit = max_concurrent_requests

        self._queue_timeout_seconds = (
            queue_timeout_ms / 1000
        )

        self._semaphore = asyncio.BoundedSemaphore(
            max_concurrent_requests
        )

        self._active_requests = 0

        self._waiting_requests = 0

    @property
    def limit(self) -> int:
        return self._limit

    @property
    def active_requests(self) -> int:
        return self._active_requests

    @property
    def waiting_requests(self) -> int:
        return self._waiting_requests

    @asynccontextmanager
    async def acquire(
        self,
    ) -> AsyncIterator[int]:
        started = perf_counter()

        self._waiting_requests += 1

        try:
            async with asyncio.timeout(
                self._queue_timeout_seconds
            ):
                await self._semaphore.acquire()

        except TimeoutError:
            raise AIConcurrencyTimeoutError(
                "Se agotó el tiempo de espera "
                "para acceder al proveedor."
            ) from None

        finally:
            self._waiting_requests -= 1

        wait_ms = int(
            (perf_counter() - started) * 1000
        )

        self._active_requests += 1

        try:
            yield wait_ms

        finally:
            self._active_requests -= 1

            self._semaphore.release()
