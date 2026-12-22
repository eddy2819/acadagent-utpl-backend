"""Offline tests for academic AI usage tracking."""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from src.ai.observability.usage import AIUsageTracker
from src.config import get_settings
from src.enums import AIProvider
from src.models.model_call import ModelCall
from src.schemas.ai_generation import (
    GenerationResponse,
    GenerationUsage,
)


@pytest.fixture
def call():
    return ModelCall(
        routing_decision_id=uuid4(),
        decision="allow",
        status="running",
        parameters={
            "model": "gemini-3.8-flash",
            "provider": "google",
        },
    )


@pytest.fixture
def response():
    return GenerationResponse(
        provider=AIProvider.GOOGLE,
        model="gemini-3.8-flash",
        status="succeeded",
        content={
            "result": "approved"
        },
        latency_ms=1200,
        attempts=2,
        retry_wait_ms=100,
        queue_wait_ms=50,
        usage=GenerationUsage(
            input_tokens=1000,
            output_tokens=500,
            reasoning_tokens=100,
            cached_tokens=200,
            total_tokens=1600,
        ),
    )


def build_tracker(
    *,
    usage: bool = True,
    costs: bool = True,
    tier: str = "standard",
) -> AIUsageTracker:
    settings = get_settings().model_copy(
        update={
            "ai_track_usage": usage,
            "ai_track_costs": costs,
            "ai_pricing_tier": tier,
        }
    )

    return AIUsageTracker(
        settings=settings
    )


def test_usage_and_cost(
    call,
    response,
):
    tracker = build_tracker()

    tracker.apply(
        call=call,
        response=response,
        reference_date=date(2026, 12, 18),
    )

    assert call.input_tokens == 1000

    assert call.output_tokens == 500

    assert call.latency_ms == 1200

    assert call.estimated_cost == Decimal(
        "0.002865"
    )

    assert call.currency == "USD"

    assert call.parameters["attempts"] == 2

    assert call.parameters["reasoning_tokens"] == 100

    assert call.parameters["cached_tokens"] == 200


def test_usage_disabled(
    call,
    response,
):
    tracker = build_tracker(
        usage=False,
        costs=False,
    )

    tracker.apply(
        call=call,
        response=response,
        reference_date=date(2026, 12, 18),
    )

    assert call.input_tokens is None

    assert call.output_tokens is None

    assert call.estimated_cost is None

    assert call.latency_ms == 1200

    assert call.parameters["usage_status"] == "disabled"


def test_cost_disabled(
    call,
    response,
):
    tracker = build_tracker(
        costs=False
    )

    tracker.apply(
        call=call,
        response=response,
        reference_date=date(2026, 12, 18),
    )

    assert call.input_tokens == 1000

    assert call.estimated_cost is None

    assert call.currency is None

    assert call.parameters["cost_status"] == "disabled"


def test_unconfigured_pricing(
    call,
    response,
):
    tracker = build_tracker(
        tier="unconfigured"
    )

    tracker.apply(
        call=call,
        response=response,
        reference_date=date(2026, 12, 18),
    )

    assert call.input_tokens == 1000

    assert call.estimated_cost is None

    assert call.parameters["cost_status"] == (
        "unconfigured"
    )


def test_response_content_not_persisted(
    call,
    response,
):
    tracker = build_tracker()

    tracker.apply(
        call=call,
        response=response,
        reference_date=date(2026, 12, 18),
    )

    assert "content" not in call.parameters

    assert "input_text" not in call.parameters

    assert "system_instruction" not in call.parameters

    assert "api_key" not in call.parameters
