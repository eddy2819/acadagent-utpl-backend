"""Offline contracts and lifecycle tests. Never call Google."""

import asyncio
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError

from src.ai.exceptions import (
    AIClientClosedError,
    AIConfigurationError,
    AIMissingCredentialsError,
    AIProviderDisabledError,
    AIProviderRateLimitError,
    AIProviderTimeoutError,
)
from src.config import get_settings
from src.enums import AIProvider
from src.integrations import gemini_client
from src.main import app
from src.schemas.ai_generation import GenerationRequest, GenerationResponse


def settings(**changes):
    values = dict(
        ai_enabled=True,
        ai_cloud_enabled=True,
        ai_anonymize_inputs=True,
        gemini_api_key=SecretStr("offline-test-key"),
    )
    values.update(changes)
    return get_settings().model_copy(update=values)


def request(**changes):
    values = dict(
        execution_id=uuid4(),
        configuration_id=uuid4(),
        agent_profile_id=uuid4(),
        policy_id=uuid4(),
        template_id=uuid4(),
        provider=AIProvider.GOOGLE,
        model="gemini-3.8-flash",
        input_text="private input",
        system_instruction="private instruction",
        max_output_tokens=128,
        timeout_ms=1500,
    )
    values.update(changes)
    return GenerationRequest(**values)


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"ai_enabled": False}, AIProviderDisabledError),
        ({"ai_cloud_enabled": False}, AIProviderDisabledError),
        ({"gemini_api_key": None}, AIMissingCredentialsError),
    ],
)
def test_blocked_before_client_creation(monkeypatch, changes, error):
    factory = Mock()
    monkeypatch.setattr(gemini_client, "_new_client", factory)
    client = gemini_client.GeminiClient(settings(**changes))
    with pytest.raises(error):
        asyncio.run(client.create_interaction(request()))
    factory.assert_not_called()


def test_sdk_lifecycle(monkeypatch):
    async def run():
        client = gemini_client.GeminiClient(settings())
        sdk = client._get_client()
        assert client._get_client() is sdk
        from google.genai.interactions import Interaction

        create = AsyncMock(return_value=Mock(spec=Interaction))
        monkeypatch.setattr(sdk.aio.interactions, "create", create)
        try:
            assert await client.create_interaction(request()) is create.return_value
            kwargs = create.await_args.kwargs
            assert (
                kwargs["store"] is False and kwargs["automatic_continuation"] is False
            )
            assert kwargs["timeout"] == 1.5
            assert kwargs["generation_config"]["max_output_tokens"] == 128
            with pytest.raises(AIConfigurationError):
                await client.create_interaction(
                    request(output_schema={"type": "object"})
                )
            with pytest.raises(AIConfigurationError):
                await client.create_interaction(request(provider=AIProvider.OLLAMA))
            create.assert_awaited_once()
        finally:
            await client.aclose()
        await client.aclose()
        with pytest.raises(AIClientClosedError):
            await client.create_interaction(request())

    asyncio.run(run())


def test_fastapi_closes_both_clients(monkeypatch):
    sdk = Mock()
    sdk.aio.aclose = AsyncMock()
    monkeypatch.setattr(gemini_client, "_new_client", lambda _: sdk)
    import src.main

    monkeypatch.setattr(src.main, "settings", settings())
    with TestClient(app):
        client = app.state.gemini_client
        assert client._get_client() is sdk
    sdk.aio.aclose.assert_awaited_once()
    sdk.close.assert_called_once()


def test_redacted_failures(monkeypatch):
    sdk = Mock()
    failure = RuntimeError("private input")
    failure.status_code = 429
    sdk.aio.interactions.create = AsyncMock(side_effect=[failure, TimeoutError()])
    monkeypatch.setattr(gemini_client, "_new_client", lambda _: sdk)

    async def run():
        client = gemini_client.GeminiClient(settings())
        for error in (AIProviderRateLimitError, AIProviderTimeoutError):
            with pytest.raises(error) as exc:
                await client.create_interaction(request())
            assert "private" not in str(exc.value)
            assert exc.value.__context__ is None

    asyncio.run(run())


def test_generation_contracts():
    assert "private" not in repr(request())
    assert "gemini_api_key" not in settings().model_dump()
    with pytest.raises(ValidationError):
        request(timeout_ms=0)
    with pytest.raises(ValidationError):
        GenerationResponse(
            provider="google", model="m", latency_ms=1, status="succeeded"
        )
    result = GenerationResponse(
        provider="google",
        model="m",
        latency_ms=1,
        status="succeeded",
        content={"value": 1},
    )
    assert result.usage.total_tokens is None
