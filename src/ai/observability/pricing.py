"""Versioned pricing catalog for generative AI providers."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal

from src.enums import AIProvider
from src.schemas.ai_generation import GenerationUsage


PricingTier = Literal[
    "free",
    "standard",
    "unconfigured",
]


MILLION = Decimal("1000000")

COST_PRECISION = Decimal("0.000001")


@dataclass(frozen=True, slots=True)
class ModelTariff:
    provider: AIProvider

    model: str

    version: str

    valid_from: date

    input_price: Decimal

    output_price: Decimal

    cached_input_price: Decimal

    valid_until: date | None = None

    currency: str = "USD"

    def applies_to(
        self,
        *,
        provider: AIProvider,
        model: str,
        reference_date: date,
    ) -> bool:
        if self.provider != provider:
            return False

        if self.model != model:
            return False

        if reference_date < self.valid_from:
            return False

        if (
            self.valid_until is not None
            and reference_date >= self.valid_until
        ):
            return False

        return True


@dataclass(frozen=True, slots=True)
class CostEstimate:
    amount: Decimal

    currency: str

    tariff_version: str


MODEL_TARIFFS: tuple[ModelTariff, ...] = (
    ModelTariff(
        provider=AIProvider.GOOGLE,
        model="gemini-3.5-flash-lite",
        version="google-flash-lite-2026-12-v1",
        valid_from=date(2026, 12, 18),
        input_price=Decimal("0.30"),
        output_price=Decimal("2.50"),
        cached_input_price=Decimal("0.03"),
    ),

    ModelTariff(
        provider=AIProvider.GOOGLE,
        model="gemini-3.8-flash",
        version="google-flash-2026-12-v1",
        valid_from=date(2026, 12, 18),
        valid_until=date(2027, 1, 1),
        input_price=Decimal("0.75"),
        output_price=Decimal("3.75"),
        cached_input_price=Decimal("0.075"),
    ),

    ModelTariff(
        provider=AIProvider.GOOGLE,
        model="gemini-3.8-flash",
        version="google-flash-2027-01-v1",
        valid_from=date(2027, 1, 1),
        input_price=Decimal("1.50"),
        output_price=Decimal("7.50"),
        cached_input_price=Decimal("0.15"),
    ),
)


class AIPricingCatalog:
    def __init__(
        self,
        tariffs: tuple[ModelTariff, ...] = MODEL_TARIFFS,
    ):
        self._tariffs = tariffs

    def find(
        self,
        *,
        provider: AIProvider,
        model: str,
        reference_date: date,
    ) -> ModelTariff | None:
        matches = [
            tariff
            for tariff in self._tariffs
            if tariff.applies_to(
                provider=provider,
                model=model,
                reference_date=reference_date,
            )
        ]

        if len(matches) != 1:
            return None

        return matches[0]

    def estimate(
        self,
        *,
        provider: AIProvider,
        model: str,
        usage: GenerationUsage,
        tier: PricingTier,
        reference_date: date,
    ) -> CostEstimate | None:
        if tier == "unconfigured":
            return None

        tariff = self.find(
            provider=provider,
            model=model,
            reference_date=reference_date,
        )

        if tariff is None:
            return None

        if (
            usage.input_tokens is None
            or usage.output_tokens is None
        ):
            return None

        cached_tokens = usage.cached_tokens or 0

        reasoning_tokens = usage.reasoning_tokens or 0

        if cached_tokens > usage.input_tokens:
            return None

        expected_total = (
            usage.input_tokens
            + usage.output_tokens
            + reasoning_tokens
        )

        if (
            usage.total_tokens is not None
            and usage.total_tokens != expected_total
        ):
            return None

        if tier == "free":
            return CostEstimate(
                amount=Decimal("0.000000"),
                currency=tariff.currency,
                tariff_version=f"{tariff.version}-free",
            )

        uncached_tokens = (
            usage.input_tokens - cached_tokens
        )

        billable_output_tokens = (
            usage.output_tokens + reasoning_tokens
        )

        input_cost = (
            Decimal(uncached_tokens)
            * tariff.input_price
        )

        cached_cost = (
            Decimal(cached_tokens)
            * tariff.cached_input_price
        )

        output_cost = (
            Decimal(billable_output_tokens)
            * tariff.output_price
        )

        total_cost = (
            input_cost
            + cached_cost
            + output_cost
        ) / MILLION

        return CostEstimate(
            amount=total_cost.quantize(
                COST_PRECISION,
                rounding=ROUND_HALF_UP,
            ),
            currency=tariff.currency,
            tariff_version=tariff.version,
        )
