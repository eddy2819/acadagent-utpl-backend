"""Administrative AI diagnostic response schemas."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
)


class AIDiagnosticContract(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )


class AIRuntimeDiagnostics(AIDiagnosticContract):
    ai_enabled: bool

    cloud_enabled: bool

    local_enabled: bool

    gemini_credentials_configured: bool

    gemini_registered: bool

    gemini_configuration_available: bool

    gemini_api_version: str

    registered_providers: list[str]

    track_usage: bool

    track_costs: bool

    pricing_tier: str

    concurrency_limit: int

    active_requests: int

    waiting_requests: int

    checked_at: datetime


class AIUsageSummary(AIDiagnosticContract):
    from_date: datetime

    to_date: datetime

    total_calls: int

    successful_calls: int

    failed_calls: int

    blocked_calls: int

    incomplete_calls: int

    cancelled_calls: int

    running_calls: int

    calls_with_usage: int

    calls_with_cost: int

    input_tokens: int | None

    output_tokens: int | None

    average_latency_ms: float | None

    maximum_latency_ms: int | None

    estimated_cost_usd: Decimal | None

    success_rate: float | None


class AIModelUsage(AIDiagnosticContract):
    provider: str

    model: str

    total_calls: int

    successful_calls: int

    calls_with_cost: int

    input_tokens: int | None

    output_tokens: int | None

    average_latency_ms: float | None

    estimated_cost_usd: Decimal | None


class AIModelCallDiagnostic(AIDiagnosticContract):
    id: UUID

    execution_id: UUID

    step_id: UUID

    node: str

    provider: str | None

    model: str | None

    status: str

    attempts: int | None

    input_tokens: int | None

    output_tokens: int | None

    reasoning_tokens: int | None

    cached_tokens: int | None

    total_tokens: int | None

    latency_ms: int | None

    estimated_cost: Decimal | None

    currency: str | None

    tariff_version: str | None

    output_valid: bool | None

    error_code: str | None

    created_at: datetime


class AIModelCallPage(AIDiagnosticContract):
    total: int

    limit: int

    offset: int

    items: list[AIModelCallDiagnostic]
