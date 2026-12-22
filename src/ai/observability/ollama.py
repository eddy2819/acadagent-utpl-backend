"""Per-worker HTTP counters. Never retain request or response bodies."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from threading import Lock
from time import perf_counter_ns
from typing import Literal

from pydantic import BaseModel, computed_field

Operation = Literal["chat", "embed"]


class OperationMetrics(BaseModel):
    requests: int = 0
    failures: int = 0
    elapsed_ms: float = 0
    input_tokens: int = 0
    output_tokens: int = 0
    load_ms: float = 0
    generation_ms: float = 0

    @computed_field
    @property
    def mean_latency_ms(self) -> float | None:
        return round(self.elapsed_ms / self.requests, 2) if self.requests else None


class OllamaMetrics:
    def __init__(self, enabled: bool):
        self.enabled = enabled
        self._lock = Lock()
        self._data = {"chat": OperationMetrics(), "embed": OperationMetrics()}

    def snapshot(self) -> dict[str, OperationMetrics]:
        with self._lock:
            return {key: value.model_copy() for key, value in self._data.items()}

    @contextmanager
    def measure(self, operation: Operation) -> Iterator[Callable[[dict], None]]:
        started = perf_counter_ns()
        counts: dict[str, int] = {}

        def capture(payload: dict) -> None:
            for key in (
                "prompt_eval_count",
                "eval_count",
                "load_duration",
                "eval_duration",
            ):
                value = payload.get(key)
                counts[key] = value if type(value) is int and 0 <= value < 2**63 else 0

        try:
            yield capture
        finally:
            if self.enabled:
                with self._lock:
                    item = self._data[operation]
                    item.requests += 1
                    item.elapsed_ms += (perf_counter_ns() - started) / 1e6
                    if not counts:
                        item.failures += 1
                    else:
                        item.input_tokens += counts["prompt_eval_count"]
                        item.output_tokens += counts["eval_count"]
                        item.load_ms += counts["load_duration"] / 1e6
                        item.generation_ms += counts["eval_duration"] / 1e6
