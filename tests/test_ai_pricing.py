"""Offline tests for AI pricing calculations."""

from datetime import date
from decimal import Decimal

import pytest

from src.ai.observability.pricing import AIPricingCatalog
from src.enums import AIProvider
from src.schemas.ai_generation import GenerationUsage


@pytest.fixture
def catalog():
    return AIPricingCatalog()


@pytest.fixture
def usage():
    return GenerationUsage(
        input_tokens=1000,
        output_tokens=500,
        reasoning_tokens=100,
        cached_tokens=200,
        total_tokens=1600,
    )


def test_flash_lite_cost(
    catalog,
    usage,
):
    result = catalog.estimate(
        provider=AIProvider.GOOGLE,
        model="gemini-3.5-flash-lite",
        usage=usage,
        tier="standard",
        reference_date=date(2026, 12, 18),
    )

    assert result is not None

    assert result.currency == "USD"

    assert result.amount == Decimal("0.001746")


def test_flash_cost(
    catalog,
    usage,
):
    result = catalog.estimate(
        provider=AIProvider.GOOGLE,
        model="gemini-3.8-flash",
        usage=usage,
        tier="standard",
        reference_date=date(2026, 12, 18),
    )

    assert result is not None

    assert result.amount == Decimal("0.002865")


def test_future_tariff(
    catalog,
    usage,
):
    result = catalog.estimate(
        provider=AIProvider.GOOGLE,
        model="gemini-3.8-flash",
        usage=usage,
        tier="standard",
        reference_date=date(2027, 1, 1),
    )

    assert result is not None

    assert result.amount == Decimal("0.005730")

    assert result.tariff_version == (
        "google-flash-2027-01-v1"
    )


def test_free_tier(
    catalog,
    usage,
):
    result = catalog.estimate(
        provider=AIProvider.GOOGLE,
        model="gemini-3.8-flash",
        usage=usage,
        tier="free",
        reference_date=date(2026, 12, 18),
    )

    assert result is not None

    assert result.amount == Decimal("0.000000")


def test_unknown_model(
    catalog,
    usage,
):
    result = catalog.estimate(
        provider=AIProvider.GOOGLE,
        model="unknown-model",
        usage=usage,
        tier="standard",
        reference_date=date(2026, 12, 18),
    )

    assert result is None


def test_unconfigured_tier(
    catalog,
    usage,
):
    result = catalog.estimate(
        provider=AIProvider.GOOGLE,
        model="gemini-3.8-flash",
        usage=usage,
        tier="unconfigured",
        reference_date=date(2026, 12, 18),
    )

    assert result is None


def test_missing_usage(catalog):
    result = catalog.estimate(
        provider=AIProvider.GOOGLE,
        model="gemini-3.8-flash",
        usage=GenerationUsage(),
        tier="standard",
        reference_date=date(2026, 12, 18),
    )

    assert result is None


def test_invalid_cached_tokens(catalog):
    result = catalog.estimate(
        provider=AIProvider.GOOGLE,
        model="gemini-3.8-flash",
        usage=GenerationUsage(
            input_tokens=100,
            output_tokens=50,
            cached_tokens=500,
        ),
        tier="standard",
        reference_date=date(2026, 12, 18),
    )

    assert result is None


def test_inconsistent_total(catalog):
    result = catalog.estimate(
        provider=AIProvider.GOOGLE,
        model="gemini-3.8-flash",
        usage=GenerationUsage(
            input_tokens=100,
            output_tokens=50,
            total_tokens=900,
        ),
        tier="standard",
        reference_date=date(2026, 12, 18),
    )

    assert result is None
