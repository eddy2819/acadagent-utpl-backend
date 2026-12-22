"""Normalize and persist model usage metrics."""

from datetime import date

from src.ai.configuration.settings import AISettings
from src.ai.observability.pricing import AIPricingCatalog
from src.enums import AIProvider
from src.models.model_call import ModelCall
from src.schemas.ai_generation import GenerationResponse


class AIUsageTracker:
    def __init__(
        self,
        *,
        settings: AISettings,
        pricing: AIPricingCatalog | None = None,
    ):
        self._settings = settings

        self._pricing = (
            pricing
            if pricing is not None
            else AIPricingCatalog()
        )

    def apply(
        self,
        *,
        call: ModelCall,
        response: GenerationResponse,
        reference_date: date,
    ) -> None:
        call.latency_ms = response.latency_ms

        parameters = {
            **(call.parameters or {}),
            "provider_request_id": (
                response.provider_request_id
            ),
            "model_version": response.model_version,
            "provider_status": response.status,
            "attempts": response.attempts,
            "queue_wait_ms": response.queue_wait_ms,
            "retry_wait_ms": response.retry_wait_ms,
        }

        call.input_tokens = None
        call.output_tokens = None

        call.estimated_cost = None
        call.currency = None
        call.tariff_version = None

        if not self._settings.ai_track_usage:
            parameters["usage_status"] = "disabled"
            parameters["cost_status"] = "disabled"

            call.parameters = parameters

            return

        usage = response.usage

        call.input_tokens = usage.input_tokens

        call.output_tokens = usage.output_tokens

        parameters.update(
            {
                "total_tokens": usage.total_tokens,
                "cached_tokens": usage.cached_tokens,
                "reasoning_tokens": usage.reasoning_tokens,
                "usage_status": (
                    "available"
                    if (
                        usage.input_tokens is not None
                        and usage.output_tokens is not None
                    )
                    else "unavailable"
                ),
            }
        )

        if response.provider == AIProvider.OLLAMA:
            if response.performance is not None:
                parameters["performance"] = response.performance.model_dump(exclude_none=True)
            parameters["cost_status"] = "local" if self._settings.ai_track_costs else "disabled"
            call.parameters = parameters
            return

        if not self._settings.ai_track_costs:
            parameters["cost_status"] = "disabled"

            call.parameters = parameters

            return

        tier = self._settings.ai_pricing_tier

        parameters["pricing_tier"] = tier

        estimate = self._pricing.estimate(
            provider=response.provider,
            model=response.model,
            usage=usage,
            tier=tier,
            reference_date=reference_date,
        )

        if estimate is None:
            parameters["cost_status"] = (
                "unconfigured"
                if tier == "unconfigured"
                else "unavailable"
            )

            call.parameters = parameters

            return

        call.estimated_cost = estimate.amount

        call.currency = estimate.currency

        call.tariff_version = estimate.tariff_version

        parameters["cost_status"] = "estimated"

        call.parameters = parameters
