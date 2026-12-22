"""Read-only diagnostics for academic AI infrastructure."""

from datetime import (
    UTC,
    datetime,
    timedelta,
)

from sqlalchemy import (
    and_,
    func,
    select,
)
from sqlalchemy.orm import Session

from src.ai.configuration.settings import AISettings
from src.ai.execution.concurrency import (
    AIConcurrencyController,
)
from src.ai.providers.factory import (
    GenerativeProviderFactory,
)
from src.enums import AIProvider
from src.models.model_call import ModelCall
from src.models.routing_decision import RoutingDecision
from src.schemas.ai_diagnostics import (
    AIModelCallDiagnostic,
    AIModelCallPage,
    AIModelUsage,
    AIRuntimeDiagnostics,
    AIUsageSummary,
)


class AIDiagnosticsService:
    def __init__(
        self,
        *,
        db: Session,
        settings: AISettings,
    ):
        self._db = db

        self._settings = settings

    def _period(
        self,
        days: int,
    ) -> tuple[datetime, datetime]:
        if not 1 <= days <= self._settings.ai_diagnostics_max_days:
            raise ValueError(
                "El período de consulta excede "
                "el límite configurado."
            )

        end = datetime.now(UTC)

        start = end - timedelta(days=days)

        return start, end

    @staticmethod
    def _date_filter(
        start: datetime,
        end: datetime,
    ):
        return and_(
            ModelCall.created_at >= start,
            ModelCall.created_at < end,
        )

    def runtime(
        self,
        *,
        providers: GenerativeProviderFactory,
        concurrency: AIConcurrencyController,
    ) -> AIRuntimeDiagnostics:
        registered = providers.registered_providers()

        gemini_registered = (
            AIProvider.GOOGLE in registered
        )

        return AIRuntimeDiagnostics(
            ai_enabled=self._settings.ai_enabled,

            cloud_enabled=self._settings.ai_cloud_enabled,

            local_enabled=self._settings.ai_local_enabled,

            gemini_credentials_configured=(
                self._settings.has_gemini_credentials
            ),

            gemini_registered=gemini_registered,

            gemini_configuration_available=(
                gemini_registered
                and self._settings.cloud_available
            ),

            gemini_api_version=(
                self._settings.gemini_api_version
            ),

            registered_providers=[
                provider.value
                for provider in registered
            ],

            track_usage=self._settings.ai_track_usage,

            track_costs=self._settings.ai_track_costs,

            pricing_tier=self._settings.ai_pricing_tier,

            concurrency_limit=concurrency.limit,

            active_requests=concurrency.active_requests,

            waiting_requests=concurrency.waiting_requests,

            checked_at=datetime.now(UTC),
        )

    def usage(
        self,
        *,
        days: int,
    ) -> AIUsageSummary:
        start, end = self._period(days)

        statement = (
            select(
                func.count(ModelCall.id).label(
                    "total_calls"
                ),

                func.count().filter(
                    ModelCall.status == "succeeded"
                ).label("successful_calls"),

                func.count().filter(
                    ModelCall.status == "failed"
                ).label("failed_calls"),

                func.count().filter(
                    ModelCall.status == "blocked"
                ).label("blocked_calls"),

                func.count().filter(
                    ModelCall.status == "incomplete"
                ).label("incomplete_calls"),

                func.count().filter(
                    ModelCall.status == "cancelled"
                ).label("cancelled_calls"),

                func.count().filter(
                    ModelCall.status == "running"
                ).label("running_calls"),

                func.count().filter(
                    ModelCall.input_tokens.is_not(None),
                    ModelCall.output_tokens.is_not(None),
                ).label("calls_with_usage"),

                func.count().filter(
                    ModelCall.estimated_cost.is_not(None),
                    ModelCall.currency == "USD",
                ).label("calls_with_cost"),

                func.sum(
                    ModelCall.input_tokens
                ).label("input_tokens"),

                func.sum(
                    ModelCall.output_tokens
                ).label("output_tokens"),

                func.avg(
                    ModelCall.latency_ms
                ).label("average_latency_ms"),

                func.max(
                    ModelCall.latency_ms
                ).label("maximum_latency_ms"),

                func.sum(
                    ModelCall.estimated_cost
                ).filter(
                    ModelCall.currency == "USD"
                ).label("estimated_cost_usd"),
            )
            .where(
                self._date_filter(start, end)
            )
        )

        row = self._db.execute(
            statement
        ).mappings().one()

        completed_calls = (
            row["total_calls"]
            - row["running_calls"]
        )

        success_rate = (
            round(
                row["successful_calls"]
                * 100
                / completed_calls,
                2,
            )
            if completed_calls
            else None
        )

        return AIUsageSummary.model_validate(
            {
                **dict(row),
                "from_date": start,
                "to_date": end,
                "success_rate": success_rate,
            }
        )

    def models(
        self,
        *,
        days: int,
    ) -> list[AIModelUsage]:
        start, end = self._period(days)

        provider = func.coalesce(
            ModelCall.parameters["provider"].as_string(),
            "unknown",
        )

        model = func.coalesce(
            ModelCall.parameters["model"].as_string(),
            "unknown",
        )

        statement = (
            select(
                provider.label("provider"),

                model.label("model"),

                func.count(
                    ModelCall.id
                ).label("total_calls"),

                func.count().filter(
                    ModelCall.status == "succeeded"
                ).label("successful_calls"),

                func.count().filter(
                    ModelCall.estimated_cost.is_not(None),
                    ModelCall.currency == "USD",
                ).label("calls_with_cost"),

                func.sum(
                    ModelCall.input_tokens
                ).label("input_tokens"),

                func.sum(
                    ModelCall.output_tokens
                ).label("output_tokens"),

                func.avg(
                    ModelCall.latency_ms
                ).label("average_latency_ms"),

                func.sum(
                    ModelCall.estimated_cost
                ).filter(
                    ModelCall.currency == "USD"
                ).label("estimated_cost_usd"),
            )
            .where(
                self._date_filter(start, end)
            )
            .group_by(
                provider,
                model,
            )
            .order_by(
                func.count(ModelCall.id).desc(),
                provider,
                model,
            )
        )

        rows = self._db.execute(
            statement
        ).mappings()

        return [
            AIModelUsage.model_validate(dict(row))
            for row in rows
        ]

    def calls(
        self,
        *,
        days: int,
        limit: int,
        offset: int,
        status: str | None = None,
        model: str | None = None,
    ) -> AIModelCallPage:
        start, end = self._period(days)

        filters = [
            self._date_filter(start, end)
        ]

        if status is not None:
            filters.append(
                ModelCall.status == status
            )

        if model is not None:
            filters.append(
                ModelCall.parameters["model"].as_string()
                == model
            )

        count_statement = (
            select(
                func.count(ModelCall.id)
            )
            .where(*filters)
        )

        total = self._db.scalar(
            count_statement
        ) or 0

        statement = (
            select(
                ModelCall,
                RoutingDecision,
            )
            .join(
                RoutingDecision,
                RoutingDecision.id
                == ModelCall.routing_decision_id,
            )
            .where(*filters)
            .order_by(
                ModelCall.created_at.desc(),
                ModelCall.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )

        rows = self._db.execute(statement)

        items = []

        for call, decision in rows:
            parameters = call.parameters or {}

            items.append(
                AIModelCallDiagnostic(
                    id=call.id,
                    execution_id=decision.execution_id,
                    step_id=decision.step_id,
                    node=decision.node,
                    provider=parameters.get("provider"),
                    model=parameters.get("model"),
                    status=call.status,
                    attempts=parameters.get("attempts"),
                    input_tokens=call.input_tokens,
                    output_tokens=call.output_tokens,
                    reasoning_tokens=parameters.get(
                        "reasoning_tokens"
                    ),
                    cached_tokens=parameters.get(
                        "cached_tokens"
                    ),
                    total_tokens=parameters.get(
                        "total_tokens"
                    ),
                    latency_ms=call.latency_ms,
                    estimated_cost=call.estimated_cost,
                    currency=call.currency,
                    tariff_version=call.tariff_version,
                    output_valid=call.output_valid,
                    error_code=call.error_code,
                    created_at=call.created_at,
                )
            )

        return AIModelCallPage(
            total=total,
            limit=limit,
            offset=offset,
            items=items,
        )
