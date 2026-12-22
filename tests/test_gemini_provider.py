"""Offline integration tests for GeminiProvider."""

import asyncio

from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from src.ai.exceptions import (
    AIProviderAuthenticationError,
    AIProviderRateLimitError,
)
from src.ai.execution.concurrency import (
    AIConcurrencyController,
)
from src.ai.providers.gemini.provider import (
    GeminiInvalidOutputError,
    GeminiProvider,
)
from src.config import get_settings
from src.enums import AIProvider
from src.schemas.ai_generation import GenerationRequest


OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "result": {
            "type": "string"
        }
    },
    "required": [
        "result"
    ],
    "additionalProperties": False,
}


def build_request(
    **changes,
) -> GenerationRequest:
    values = {
        "execution_id": uuid4(),
        "configuration_id": uuid4(),
        "agent_profile_id": uuid4(),
        "template_id": uuid4(),
        "policy_id": uuid4(),
        "provider": AIProvider.GOOGLE,
        "model": "gemini-3.8-flash",
        "system_instruction": "Evaluate academic content.",
        "input_text": '{"proposal":"Academic example"}',
        "output_schema": OUTPUT_SCHEMA,
        "max_output_tokens": 256,
        "temperature": 0.1,
        "timeout_ms": 5000,
        "max_retries": 1,
    }

    values.update(changes)

    return GenerationRequest(**values)


def build_interaction(
    *,
    status: str = "completed",
    text: str = '{"result":"valid"}',
) -> dict:
    return {
        "id": "offline-interaction",
        "status": status,
        "output_text": text,
        "model_version": "offline-version",
        "usage": {
            "total_input_tokens": 100,
            "total_output_tokens": 25,
            "total_thought_tokens": 5,
            "total_cached_tokens": 0,
            "total_tokens": 130,
        },
    }


@pytest.fixture
def provider():
    settings = get_settings().model_copy(
        update={
            "ai_max_retries": 1,
            "ai_retry_initial_delay_ms": 1,
            "ai_retry_max_delay_ms": 10,
            "ai_execution_timeout_ms": 5000,
        }
    )

    client = AsyncMock()

    concurrency = AIConcurrencyController(
        max_concurrent_requests=2,
        queue_timeout_ms=1000,
    )

    instance = GeminiProvider(
        client=client,
        settings=settings,
        concurrency=concurrency,
    )

    return instance, client


def test_structured_generation(provider):
    instance, client = provider

    client.create_interaction.return_value = (
        build_interaction()
    )

    response = asyncio.run(
        instance.generate(
            build_request()
        )
    )

    assert response.status == "succeeded"

    assert response.content == {
        "result": "valid"
    }

    assert response.usage.input_tokens == 100

    assert response.usage.output_tokens == 25

    assert response.usage.reasoning_tokens == 5

    assert response.attempts == 1

    client.create_interaction.assert_awaited_once()


def test_invalid_json_preserves_usage(provider):
    instance, client = provider

    client.create_interaction.return_value = (
        build_interaction(
            text="invalid-json"
        )
    )

    with pytest.raises(GeminiInvalidOutputError) as captured:
        asyncio.run(
            instance.generate(
                build_request()
            )
        )

    response = captured.value.response

    assert response.status == "failed"

    assert response.usage.input_tokens == 100

    assert response.usage.output_tokens == 25


def test_invalid_schema(provider):
    instance, client = provider

    client.create_interaction.return_value = (
        build_interaction(
            text='{"unexpected":"value"}'
        )
    )

    with pytest.raises(GeminiInvalidOutputError):
        asyncio.run(
            instance.generate(
                build_request()
            )
        )


def test_incomplete_generation(provider):
    instance, client = provider

    client.create_interaction.return_value = (
        build_interaction(
            status="incomplete"
        )
    )

    response = asyncio.run(
        instance.generate(
            build_request()
        )
    )

    assert response.status == "incomplete"

    assert response.content is None


def test_blocked_generation(provider):
    instance, client = provider

    client.create_interaction.return_value = (
        build_interaction(
            status="blocked"
        )
    )

    response = asyncio.run(
        instance.generate(
            build_request()
        )
    )

    assert response.status == "blocked"


def test_transient_failure_retries(provider):
    instance, client = provider

    client.create_interaction.side_effect = [
        AIProviderRateLimitError(
            "Temporary rate limit",
            status_code=429,
        ),
        build_interaction(),
    ]

    response = asyncio.run(
        instance.generate(
            build_request()
        )
    )

    assert response.status == "succeeded"

    assert response.attempts == 2

    assert client.create_interaction.await_count == 2


def test_authentication_failure_does_not_retry(provider):
    instance, client = provider

    client.create_interaction.side_effect = (
        AIProviderAuthenticationError(
            "Authentication rejected",
            status_code=401,
        )
    )

    with pytest.raises(AIProviderAuthenticationError):
        asyncio.run(
            instance.generate(
                build_request()
            )
        )

    assert client.create_interaction.await_count == 1


def test_token_count(provider):
    instance, client = provider

    client.count_tokens.return_value = 150

    count = asyncio.run(
        instance.count_tokens(
            build_request()
        )
    )

    assert count == 150

    client.count_tokens.assert_awaited_once()
