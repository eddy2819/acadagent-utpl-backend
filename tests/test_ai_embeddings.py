"""Offline Ollama embeddings with simulated transport and published settings."""

import asyncio
import json
from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from pydantic import ValidationError

from src.ai.configuration.defaults import AIDefaultConfigurationFactory
from src.ai.configuration.registry import AIProviderRegistry
from src.ai.configuration.resolver import AIConfigurationResolver
from src.ai.exceptions import (
    AIConfigurationError,
    AIExecutionDeadlineError,
    AIProviderDisabledError,
    AIUnsupportedCapabilityError,
    OllamaContextError,
    OllamaInvalidResponseError,
)
from src.ai.execution.concurrency import AIConcurrencyController
from src.ai.providers.ollama.embedding_provider import OllamaEmbeddingProvider
from src.api.dependencies import get_ai_embedding_service
from src.config import get_settings
from src.integrations.ollama_client import OllamaClient
from src.main import app
from src.services.ai.embedding_service import AIEmbeddingService

MODEL = "qwen3-embedding:0.6b"


def vector(index=0):
    values = [0.0] * 1024
    values[index] = 1.0
    return values


def run(handler, texts=("0",), *, single=False, config_error=None, **overrides):
    settings = get_settings().model_copy(
        update=dict(
            ai_enabled=True,
            ai_local_enabled=True,
            ollama_embedding_model=MODEL,
            ai_embedding_batch_size=2,
            ollama_verify_models=False,
            ai_max_retries=1,
            ai_retry_initial_delay_ms=1,
            ai_retry_max_delay_ms=2,
        )
        | overrides
    )
    config = AIDefaultConfigurationFactory(
        settings, AIProviderRegistry(settings)
    ).embeddings()
    sessions = MagicMock()

    async def execute():
        client = OllamaClient(settings, transport=httpx.MockTransport(handler))
        limit = AIConcurrencyController(max_concurrent_requests=1, queue_timeout_ms=500)
        provider = OllamaEmbeddingProvider(
            client=client, settings=settings, concurrency=limit
        )
        service = AIEmbeddingService(
            sessions=sessions, settings=settings, provider=provider
        )
        try:
            with patch.object(
                AIConfigurationResolver,
                "resolve_configuration",
                return_value=config,
                side_effect=config_error,
            ) as resolve:
                result = (
                    await service.embed_one(texts[0])
                    if single
                    else await service.embed_many(texts)
                )
                resolve.assert_called_once()
                sessions.return_value.__exit__.assert_called_once()
                return result
        finally:
            assert limit.active_requests == limit.waiting_requests == 0
            await client.aclose()

    return asyncio.run(execute())


def test_ordered_batches_retry_and_usage():
    sizes = []

    def handler(req):
        assert req.url.path == "/api/embed"
        payload = json.loads(req.content)
        assert payload["model"] == MODEL
        assert payload["truncate"] is False
        inputs = payload["input"]
        sizes.append(len(inputs))
        if len(sizes) == 1:
            return httpx.Response(503)
        return httpx.Response(
            200,
            json={
                "model": MODEL,
                "embeddings": [vector(int(x)) for x in inputs],
                "prompt_eval_count": len(inputs) * 3,
            },
        )

    result = run(handler, ["4", "1", "3", "1", "0"])
    assert sizes == [2, 2, 2, 1]
    assert [row.index(1) for row in result.vectors] == [4, 1, 3, 1, 0]
    assert (result.batches, result.attempts, result.input_tokens) == (3, 4, 15)
    assert result.dimension == 1024 and "vectors=" not in repr(result)


def test_single_checks_only_embedding_capability():
    paths = []

    def handler(req):
        paths.append(req.url.path)
        assert json.loads(req.content)["model"] == MODEL
        if req.url.path == "/api/show":
            return httpx.Response(200, json={"capabilities": ["embedding"]})
        return httpx.Response(200, json={"model": MODEL, "embeddings": [vector()]})

    result = run(handler, single=True, ollama_verify_models=True)
    assert paths == ["/api/show", "/api/embed"]
    assert result.input_tokens is None and result.vectors == (tuple(vector()),)


@pytest.mark.parametrize(
    "bad",
    [
        "count",
        "dimension",
        "model",
        "nan",
        "zero",
        "norm",
        "boolean",
        "string",
        "infinite",
    ],
)
def test_bad_vectors_rejected(bad):
    def handler(req):
        data = {"model": MODEL, "embeddings": [vector()]}
        if bad == "count":
            data["embeddings"].append(vector())
        elif bad == "dimension":
            data["embeddings"][0].pop()
        elif bad == "model":
            data["model"] = "other"
        else:
            data["embeddings"][0][0] = {
                "nan": float("nan"),
                "zero": 0,
                "norm": 2,
                "boolean": True,
                "string": "1",
                "infinite": float("inf"),
            }[bad]
        return httpx.Response(200, content=json.dumps(data))

    with pytest.raises(OllamaInvalidResponseError):
        run(handler)


def test_second_batch_fails_without_partial_results():
    def handler(req):
        if json.loads(req.content)["input"] == ["2"]:
            return httpx.Response(
                400, json={"error": "context length exceeded: private"}
            )
        return httpx.Response(
            200, json={"model": MODEL, "embeddings": [vector(), vector()]}
        )

    with pytest.raises(OllamaContextError) as error:
        run(handler, ["0", "1", "2"])
    assert "private" not in str(error.value)


@pytest.mark.parametrize("texts", [[], [" "], ["0", ""], "raw string"])
def test_invalid_texts(texts):
    with pytest.raises((ValidationError, ValueError)):
        run(lambda req: pytest.fail("Unexpected HTTP"), texts)


def test_disabled():
    with pytest.raises(AIProviderDisabledError):
        run(lambda req: pytest.fail("Unexpected HTTP"), ai_local_enabled=False)


def test_wrong_capability():
    def handler(req):
        assert req.url.path == "/api/show"
        return httpx.Response(200, json={"capabilities": ["completion"]})

    with pytest.raises(AIUnsupportedCapabilityError):
        run(handler, ollama_verify_models=True)


def test_deadline():
    async def handler(req):
        await asyncio.sleep(2)

    with pytest.raises(AIExecutionDeadlineError):
        run(handler, ai_execution_timeout_ms=40)


def test_unpublished_fails_before_http():
    with pytest.raises(AIConfigurationError):
        run(
            lambda req: pytest.fail("Unexpected HTTP"),
            config_error=AIConfigurationError("draft"),
        )


def test_lifespan_dependency():
    with TestClient(app):
        service = get_ai_embedding_service(Request({"type": "http", "app": app}))
        assert isinstance(service, AIEmbeddingService)
        assert isinstance(app.state.embedding_provider, OllamaEmbeddingProvider)
        assert not app.state.ollama_client.initialized
    assert app.state.ollama_client.closed
