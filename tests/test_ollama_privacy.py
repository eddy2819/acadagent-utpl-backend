import asyncio
import json

import httpx
import pytest

from src.ai.exceptions import (
    OllamaConnectionError,
    OllamaContextError,
    OllamaInvalidResponseError,
)
from src.ai.execution.concurrency import AIConcurrencyController
from src.ai.privacy.semantic import SemanticDetector
from src.config import get_settings
from src.integrations.ollama_client import OllamaClient

CLEAN = json.dumps(
    dict.fromkeys(
        ("person", "identifier", "contact", "location", "health", "secret", "other"),
        False,
    )
)


@pytest.mark.parametrize(
    "content,reason",
    [
        (CLEAN, "length"),
        ('{"person":true,' + CLEAN[1:], "stop"),
        (CLEAN.replace("false", "0", 1), "stop"),
        ("{}", "stop"),
        ('{"text":"private",' + CLEAN[1:], "stop"),
    ],
)
def test_rejects_unsafe_response(content, reason):
    settings = get_settings().model_copy(
        update=dict(ai_enabled=True, ai_local_enabled=True, ollama_verify_models=False)
    )

    def handler(request):
        return httpx.Response(
            200,
            json=dict(
                model=settings.ollama_chat_model,
                done=True,
                done_reason=reason,
                message=dict(role="assistant", content=content),
            ),
        )

    async def run():
        async with OllamaClient(
            settings, transport=httpx.MockTransport(handler)
        ) as client:
            detector = SemanticDetector(
                client,
                settings,
                AIConcurrencyController(
                    max_concurrent_requests=1, queue_timeout_ms=300
                ),
            )
            with pytest.raises(OllamaInvalidResponseError):
                await detector.scan({"source_syllabus": "demo"})
            with pytest.raises(OllamaContextError):
                await detector.scan({"source_syllabus": "x" * settings.ollama_num_ctx})

    asyncio.run(run())


@pytest.mark.parametrize("enabled", [True, False])
def test_local_metrics(enabled):
    settings = get_settings().model_copy(
        update=dict(ai_enabled=True, ai_local_enabled=True, ai_track_usage=enabled)
    )

    def handler(request):
        if b"offline" in request.content:
            raise httpx.ConnectError("offline")
        return httpx.Response(
            200,
            json={
                "prompt_eval_count": 5,
                "load_duration": 2000000,
                "embeddings": [[1.0]],
            },
        )

    async def run():
        async with OllamaClient(
            settings, transport=httpx.MockTransport(handler)
        ) as client:
            await client.embed(("private",), timeout_ms=1000)
            with pytest.raises(OllamaConnectionError):
                await client.embed(("offline",), timeout_ms=1000)
            stats = client.metrics.snapshot()["embed"]
            assert stats.requests == (2 if enabled else 0)
            assert stats.failures == int(enabled)
            assert stats.input_tokens == (5 if enabled else 0)
            assert stats.load_ms == (2 if enabled else 0)
            assert "private" not in stats.model_dump_json()

    asyncio.run(run())
