"""Local provider integration with in-memory HTTP responses."""

import asyncio
import json
from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from src.ai.configuration.defaults import AIDefaultConfigurationFactory
from src.ai.configuration.registry import AIProviderRegistry
from src.ai.configuration.resolver import AIConfigurationResolver
from src.ai.exceptions import (
    AIExecutionDeadlineError,
    AIPolicyViolationError,
    AIProviderDisabledError,
    AIUnsupportedCapabilityError,
    OllamaContextError,
    OllamaMemoryError,
    OllamaModelNotInstalledError,
    OllamaQueueFullError,
)
from src.ai.execution.concurrency import AIConcurrencyController
from src.ai.observability.usage import AIUsageTracker
from src.ai.providers.ollama.provider import OllamaProvider
from src.ai.providers.ollama.response_adapter import OllamaInvalidOutputError
from src.config import get_settings
from src.enums import AIAgent, AIAllowedField, AINode, AIProvider
from src.integrations.ollama_client import OllamaClient
from src.main import app
from src.models.model_call import ModelCall
from src.schemas.ai_generation import GenerationRequest
from src.schemas.ai_prompt import AIResolvedTemplate
from src.services.ai.model_call_service import AIModelCallService

MODEL = "qwen3:4b"


def request():
    return GenerationRequest(
        execution_id=uuid4(),
        configuration_id=uuid4(),
        agent_profile_id=uuid4(),
        template_id=uuid4(),
        policy_id=uuid4(),
        provider=AIProvider.OLLAMA,
        model=MODEL,
        system_instruction="Extrae el nombre.",
        input_text="contenido privado",
        output_schema={
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "required": ["name"],
        },
        max_output_tokens=64,
        max_retries=2,
        timeout_ms=1000,
    )


def build(handler, **changes):
    defaults = dict(
        ai_enabled=True,
        ai_local_enabled=True,
        ollama_verify_models=True,
        ollama_chat_model=MODEL,
        ai_track_usage=True,
        ai_track_costs=True,
        ai_retry_initial_delay_ms=2,
        ai_retry_max_delay_ms=3,
        ai_max_retries=1,
    )
    settings = get_settings().model_copy(update=defaults | changes)
    client = OllamaClient(settings, transport=httpx.MockTransport(handler))
    limit = AIConcurrencyController(max_concurrent_requests=1, queue_timeout_ms=500)
    return (
        OllamaProvider(client=client, settings=settings, concurrency=limit),
        limit,
        settings,
    )


def success(content='{"name":"SQL"}'):
    return httpx.Response(
        200,
        json={
            "model": MODEL,
            "message": {"role": "assistant", "content": content},
            "done": True,
            "done_reason": "stop",
            "prompt_eval_count": 50,
            "eval_count": 10,
            "eval_duration": 500000000,
        },
    )


def test_lifespan_registers_and_closes_local_client():
    with TestClient(app):
        state = app.state
        assert isinstance(state.ai_providers.get(AIProvider.OLLAMA), OllamaProvider)
        assert state.ai_providers.get(AIProvider.GOOGLE)
        assert state.ai_concurrency is not state.ollama_concurrency
        assert not state.ollama_client.initialized
    assert state.ollama_client.closed


def test_only_chat_model_verified_then_retry_and_track():
    paths = []

    def handler(req):
        paths.append(req.url.path)
        data = json.loads(req.content)
        assert data["model"] == MODEL
        if req.url.path == "/api/show":
            return httpx.Response(200, json={"capabilities": ["completion"]})
        assert data["format"] == request().output_schema
        if len(paths) == 2:
            return httpx.Response(503, json={"error": "queue full"})
        return success()

    async def run():
        provider, limit, settings = build(handler)
        try:
            response = await provider.generate(request())
            assert paths == ["/api/show", "/api/chat", "/api/chat"]
            assert response.attempts == 2 and response.content == {"name": "SQL"}
            assert limit.active_requests == 0
            call = ModelCall(parameters={})
            AIUsageTracker(settings=settings).apply(
                call=call, response=response, reference_date=date.today()
            )
            assert call.input_tokens == 50 and call.output_tokens == 10
            assert (
                call.estimated_cost is None
                and call.parameters["cost_status"] == "local"
            )
            assert call.parameters["performance"]["tokens_per_second"] == 20
            assert "privado" not in str(call.parameters)
        finally:
            await provider.aclose()

    asyncio.run(run())


@pytest.mark.parametrize(
    ("status", "message", "error", "attempts"),
    [
        (500, "out of memory", OllamaMemoryError, 1),
        (400, "context length exceeded", OllamaContextError, 1),
        (404, "missing model", OllamaModelNotInstalledError, 1),
        (429, "busy", OllamaQueueFullError, 2),
    ],
)
def test_http_errors(status, message, error, attempts):
    paths = []

    def handler(req):
        paths.append(req.url.path)
        return httpx.Response(status, json={"error": message + " privado"})

    async def run():
        provider, limit, _ = build(handler, ollama_verify_models=False)
        try:
            with pytest.raises(error) as exc:
                await provider.generate(request())
            assert "privado" not in str(exc.value)
            assert exc.value.attempts == len(paths) == attempts
            assert limit.active_requests == 0
        finally:
            await provider.aclose()

    asyncio.run(run())


def test_disabled_or_incompatible_never_sends_content():
    def handler(req):
        assert req.url.path == "/api/show"
        return httpx.Response(200, json={"capabilities": ["embedding"]})

    async def run():
        for enabled, error in [
            (False, AIProviderDisabledError),
            (True, AIUnsupportedCapabilityError),
        ]:
            provider, _, _ = build(handler, ai_local_enabled=enabled)
            try:
                with pytest.raises(error):
                    await provider.generate(request())
            finally:
                await provider.aclose()

    asyncio.run(run())


def test_deadline_releases_slot():
    async def slow(req):
        await asyncio.sleep(5)

    async def run():
        provider, limit, _ = build(slow, ai_execution_timeout_ms=30)
        try:
            with pytest.raises(AIExecutionDeadlineError):
                await provider.generate(request())
            assert limit.active_requests == limit.waiting_requests == 0
        finally:
            await provider.aclose()

    asyncio.run(run())


def test_invalid_output_preserves_usage():
    async def run():
        provider, _, _ = build(lambda req: success("{}"), ollama_verify_models=False)
        try:
            with pytest.raises(OllamaInvalidOutputError) as error:
                await provider.generate(request())
            assert error.value.response.usage.total_tokens == 60
            assert error.value.response.content is None
        finally:
            await provider.aclose()

    asyncio.run(run())


def test_document_profile_policy_template_and_trace():
    def handler(req):
        body = json.loads(req.content)
        assert body["messages"][0]["content"] == "Extrae el nombre."
        assert json.loads(body["messages"][1]["content"]) == {
            "source_syllabus": "privado"
        }
        assert body["options"]["num_predict"] == 64
        return success()

    provider, _, settings = build(handler, ollama_verify_models=False)
    db = Mock()
    resolver = AIConfigurationResolver(db)
    resolver.policies.settings = settings
    policy = SimpleNamespace(
        id=uuid4(),
        version=2,
        filter_version="1.0.0",
        allowed_fields=["source_syllabus"],
        allow_cloud=False,
    )
    resolver.policies.current = Mock(return_value=policy)
    execution = SimpleNamespace(
        id=uuid4(), process_type="course_equivalency", workflow_version="1.0.0"
    )
    profile = SimpleNamespace(
        id=uuid4(),
        version=3,
        token_limit=64,
        configuration_id=uuid4(),
        template_id=uuid4(),
    )
    resolver.profiles.get_execution = Mock(return_value=execution)
    resolver.profiles.bind_execution = Mock(return_value=profile)
    config = AIDefaultConfigurationFactory(
        settings, AIProviderRegistry(settings)
    ).document_extraction()
    resolver.configurations.resolve_published = Mock(return_value=config)
    resolver.templates.resolve = Mock(
        return_value=AIResolvedTemplate(
            id=profile.template_id,
            code="SYLLABUS",
            version=1,
            git_commit="a" * 40,
            sha256="b" * 64,
            content="Extrae el nombre.",
            input_schema={"type": "object", "required": ["source_syllabus"]},
            output_schema=request().output_schema,
        )
    )
    resolved = resolver.resolve_execution(
        execution_id=execution.id,
        agent=AIAgent.ORCHESTRATOR,
        node=AINode.EXTRACT_SYLLABUS,
        requested_fields=frozenset({AIAllowedField.SOURCE_SYLLABUS}),
    )
    generation = resolver.prepare_request(resolved, {"source_syllabus": "privado"})
    assert generation.provider == AIProvider.OLLAMA
    assert (
        generation.policy_id == policy.id and generation.agent_profile_id == profile.id
    )
    call = AIModelCallService.create(
        db=db,
        decision=SimpleNamespace(id=uuid4(), decision="allow"),
        resolved=resolved,
        request=generation,
    )
    assert call.parameters["destination"] == "local"
    assert call.parameters["node"] == "extract_syllabus"
    assert call.parameters["agent_profile_version"] == 3
    assert "privado" not in str(call.parameters)

    async def run():
        try:
            response = await provider.generate(generation)
            assert response.content == {"name": "SQL"}
        finally:
            await provider.aclose()

    asyncio.run(run())
    policy.allowed_fields = []
    with pytest.raises(AIPolicyViolationError):
        resolver.prepare_request(resolved, {"source_syllabus": "privado"})


def test_parallel_calls_use_one_slot():
    active = 0
    peak = 0

    async def handler(req):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.015)
        active -= 1
        return success()

    async def run():
        provider, limit, _ = build(handler, ollama_verify_models=False)
        try:
            responses = await asyncio.gather(
                *(provider.generate(request()) for _ in range(3))
            )
            assert peak == 1
            assert max(r.queue_wait_ms for r in responses) > 0
            assert limit.active_requests == limit.waiting_requests == 0
        finally:
            await provider.aclose()

    asyncio.run(run())
