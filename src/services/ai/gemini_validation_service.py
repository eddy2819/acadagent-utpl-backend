"""Run controlled Gemini validation using synthetic inputs."""

import asyncio

from dataclasses import dataclass
from time import perf_counter
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from src.ai.configuration.gemini_validation import (
    GEMINI_ROLES,
    VALIDATION_CASES,
    VALIDATION_MAX_OUTPUT_TOKENS,
    VALIDATION_VERSION,
    GeminiValidationCase,
)
from src.ai.configuration.settings import AISettings
from src.ai.exceptions import (
    AIConfigurationError,
    AIError,
    AIProviderError,
    AIProviderTimeoutError,
)
from src.ai.providers.gemini.provider import GeminiProvider
from src.enums import (
    AIConfigurationCode,
    AIExecutionMode,
    AIProvider,
)
from src.models.ai_configuration import AIConfiguration
from src.schemas.ai_generation import (
    GenerationRequest,
    GenerationResponse,
)
from src.schemas.ai_gemini_validation import (
    GeminiCaseResult,
    GeminiValidationAttempt,
    GeminiValidationBudgetSummary,
    GeminiValidationReport,
    GeminiValidationScope,
)
from src.schemas.ai_runtime import AIRuntimeConfiguration
from src.schemas.ai_supervision import AIReviewResult
from src.services.ai.common import utc_now
from src.services.ai.configuration_service import (
    AIConfigurationService,
)
from src.services.ai.provider_verification import (
    runtime_fingerprint,
)
from src.ai.execution.gemini_validation_budget import (
    GeminiValidationBudget,
)

from src.services.ai.gemini_validation_policy import (
    GeminiValidationPolicy,
    ValidationErrorDecision,
)



@dataclass(frozen=True, slots=True)
class ValidationConfiguration:
    id: UUID
    runtime: AIRuntimeConfiguration


class GeminiValidationService:
    """Validate registered Gemini configurations before publication."""

    def __init__(
        self,
        *,
        sessions: sessionmaker[Session],
        provider: GeminiProvider,
        settings: AISettings,
    ):
        self._sessions = sessions

        self._provider = provider

        self._settings = settings

        self._policy = GeminiValidationPolicy(
            settings=settings,
        )
    def _load_configurations(
        self,
    ) -> dict[
        AIConfigurationCode,
        ValidationConfiguration,
    ]:
        configurations = {}

        with self._sessions() as db:
            service = AIConfigurationService(db)

            for role in sorted(GEMINI_ROLES):
                statement = (
                    select(AIConfiguration)
                    .where(AIConfiguration.code == role.value)
                    .order_by(AIConfiguration.version.desc())
                    .limit(1)
                )

                row = db.scalar(statement)

                if row is None:
                    raise AIConfigurationError(
                        f"No existe configuración para {role.value}."
                    )

                runtime = service.to_runtime(
                    row,
                    require_enabled=True,
                )

                if (
                    runtime.provider != AIProvider.GOOGLE
                    or runtime.mode != AIExecutionMode.CLOUD
                    or runtime.generation is None
                ):
                    raise AIConfigurationError(
                        f"Configuración incompatible: {role.value}."
                    )

                configurations[role] = ValidationConfiguration(
                    id=row.id,
                    runtime=runtime,
                )

        return configurations

    def _validate_environment(self) -> None:
        if not self._settings.cloud_available:
            raise AIConfigurationError(
                "Gemini no está habilitado o faltan credenciales."
            )

        if not self._settings.ai_anonymize_inputs:
            raise AIConfigurationError("La anonimización debe permanecer habilitada.")

        if not self._settings.ai_require_human_review:
            raise AIConfigurationError("La revisión humana debe permanecer habilitada.")


    def _build_request(
        self,
        *,
        run_id: UUID,
        case: GeminiValidationCase,
        configuration: ValidationConfiguration,
    ) -> GenerationRequest:
        runtime = configuration.runtime

        generation = runtime.generation

        if generation is None:
            raise AIConfigurationError(
                "Faltan parámetros generativos."
            )

        return GenerationRequest(
            execution_id=run_id,
            configuration_id=configuration.id,
            agent_profile_id=uuid4(),
            template_id=uuid4(),
            policy_id=uuid4(),
            provider=runtime.provider,
            model=runtime.model,
            system_instruction=case.instruction,
            input_text=case.input_text,
            output_schema=case.output_schema,
            max_output_tokens=min(
                generation.max_output_tokens,
                VALIDATION_MAX_OUTPUT_TOKENS,
            ),
            temperature=generation.temperature,
            timeout_ms=self._policy.resolve_timeout_ms(
                runtime,
            ),

            # El servicio de validación administra los
            # reintentos para registrar cada intento.
            max_retries=0,
        )

    @staticmethod
    def validate_result(
        case: GeminiValidationCase,
        response: GenerationResponse,
    ) -> str | None:
        if response.status != "succeeded":
            return f"generation_{response.status}"

        content = response.content

        if content is None:
            return "missing_structured_content"

        for key, expected in case.expected.items():
            actual = content.get(key)

            if type(actual) is not type(expected):
                return "unexpected_result_type"

            if actual != expected:
                return "unexpected_result_value"

        if "decision" in case.expected:
            try:
                review = AIReviewResult.model_validate(content)

            except ValidationError:
                return "invalid_review_contract"

            if case.code == "detect_inconsistency":
                if not any(
                    finding.criterion == "workload" and finding.severity.value == "high"
                    for finding in review.findings
                ):
                    return "missing_inconsistency_finding"

            if case.code == "final_report_review":
                if not any(
                    finding.severity.value == "critical" for finding in review.findings
                ):
                    return "missing_critical_finding"

        if response.usage.input_tokens is None or response.usage.output_tokens is None:
            return "missing_usage_metrics"

        return None

    @staticmethod
    def _select_cases(
        *,
        configurations: dict[
            AIConfigurationCode,
            ValidationConfiguration,
        ],
        model: str | None,
        role: AIConfigurationCode | None,
        case_code: str | None,
    ) -> tuple[GeminiValidationCase, ...]:
        filters = sum(
            value is not None
            for value in (
                model,
                role,
                case_code,
            )
        )

        if filters > 1:
            raise AIConfigurationError(
                "Solo se permite un filtro de validación."
            )

        selected = tuple(
            case
            for case in VALIDATION_CASES
            if (
                role is None
                or case.role == role
            )
            and (
                case_code is None
                or case.code == case_code
            )
            and (
                model is None
                or configurations[case.role].runtime.model
                == model
            )
        )

        if not selected:
            raise AIConfigurationError(
                "No existen casos para el filtro solicitado."
            )

        return selected

    async def _run_case(
        self,
        *,
        run_id: UUID,
        case: GeminiValidationCase,
        configuration: ValidationConfiguration,
        budget: GeminiValidationBudget,
    ) -> tuple[
        GeminiCaseResult,
        str | None,
    ]:
        runtime = configuration.runtime

        request = self._build_request(
            run_id=run_id,
            case=case,
            configuration=configuration,
        )

        max_retries = self._policy.resolve_max_retries(
            runtime,
        )

        history: list[GeminiValidationAttempt] = []

        stop_reason: str | None = None

        for attempt_number in range(
            1,
            max_retries + 2,
        ):
            budget_error = budget.check(
                output_tokens=request.max_output_tokens,
            )

            if budget_error is not None:
                stop_reason = budget_error
                break

            timeout_ms = budget.available_timeout_ms(
                request.timeout_ms,
            )

            if timeout_ms < 1000:
                stop_reason = "validation_duration_exhausted"
                break

            attempt_request = request.model_copy(
                update={
                    "timeout_ms": timeout_ms,
                }
            )

            budget.reserve(
                output_tokens=request.max_output_tokens,
            )

            (
                attempt_result,
                provider_error,
                decision,
            ) = await self._execute_attempt(
                request=attempt_request,
                case=case,
                attempt=attempt_number,
            )

            history.append(attempt_result)

            budget.register_latency(
                attempt_result.latency_ms,
            )

            if attempt_result.status == "passed":
                break

            if decision is None:
                break

            if provider_error is None:
                break

            if not decision.retry_allowed:
                break

            if attempt_number > max_retries:
                break

            budget_error = budget.check(
                output_tokens=request.max_output_tokens,
            )

            if budget_error is not None:
                stop_reason = budget_error
                break

            delay = self._policy.retry_delay_seconds(
                attempt=attempt_number,
                error=provider_error,
            )

            if not budget.can_wait(delay):
                stop_reason = (
                    "validation_retry_time_exhausted"
                )

                break

            wait_started = perf_counter()

            await asyncio.sleep(delay)

            wait_ms = int(
                (perf_counter() - wait_started) * 1000
            )

            budget.register_retry_wait(
                wait_ms,
            )

            history[-1] = attempt_result.model_copy(
                update={
                    "retry_wait_ms": wait_ms,
                }
            )

        if not history:
            reason = (
                stop_reason
                or "validation_not_executed"
            )

            return (
                self._pending_result(
                    case=case,
                    configuration=configuration,
                    reason=reason,
                ),
                reason,
            )

        last_attempt = history[-1]

        result = GeminiCaseResult(
            case_code=case.code,
            role=case.role,
            configuration_id=configuration.id,
            configuration_version=runtime.version,
            configuration_fingerprint=runtime_fingerprint(
                runtime,
            ),
            model=runtime.model,
            status=last_attempt.status,
            attempts=len(history),
            latency_ms=sum(
                item.latency_ms
                for item in history
            ),
            retry_wait_ms=sum(
                item.retry_wait_ms
                for item in history
            ),
            input_tokens=last_attempt.input_tokens,
            output_tokens=last_attempt.output_tokens,
            total_tokens=last_attempt.total_tokens,
            reasoning_tokens=last_attempt.reasoning_tokens,
            error_code=last_attempt.error_code,
            http_status=last_attempt.http_status,
            recoverable=last_attempt.recoverable,
            retry_after_seconds=(
                last_attempt.retry_after_seconds
            ),
            attempt_history=tuple(history),
        )

        return (
            result,
            stop_reason,
        )


    @staticmethod
    def _pending_result(
        *,
        case: GeminiValidationCase,
        configuration: ValidationConfiguration,
        reason: str,
    ) -> GeminiCaseResult:
        runtime = configuration.runtime

        return GeminiCaseResult(
            case_code=case.code,
            role=case.role,
            configuration_id=configuration.id,
            configuration_version=runtime.version,
            configuration_fingerprint=runtime_fingerprint(
                runtime,
            ),
            model=runtime.model,
            status="pending",
            attempts=0,
            latency_ms=0,
            pending_reason=reason,
        )


    async def _execute_attempt(
        self,
        *,
        request: GenerationRequest,
        case: GeminiValidationCase,
        attempt: int,
    ) -> tuple[
        GeminiValidationAttempt,
        AIProviderError | None,
        ValidationErrorDecision | None,
    ]:
        started = perf_counter()

        response: GenerationResponse | None = None

        provider_error: AIProviderError | None = None

        decision: ValidationErrorDecision | None = None

        error_code: str | None = None

        try:
            async with asyncio.timeout(
                request.timeout_ms / 1000
            ):
                response = (
                    await self._provider.generate_structured(
                        request,
                    )
                )

            if (
                response.provider != request.provider
                or response.model != request.model
            ):
                error_code = "unexpected_provider_or_model"

            else:
                error_code = self.validate_result(
                    case,
                    response,
                )

        except TimeoutError:
            provider_error = AIProviderTimeoutError(
                "La validación excedió el tiempo permitido."
            )

            decision = self._policy.classify(
                provider_error,
            )

            error_code = decision.code

        except AIError as error:
            decision = self._policy.classify(
                error,
            )

            error_code = decision.code

            if isinstance(error, AIProviderError):
                provider_error = error

            partial_response = getattr(
                error,
                "response",
                None,
            )

            if isinstance(
                partial_response,
                GenerationResponse,
            ):
                response = partial_response

        latency_ms = int(
            (perf_counter() - started) * 1000
        )

        usage = (
            response.usage
            if response is not None
            else None
        )

        result = GeminiValidationAttempt(
            attempt=attempt,
            status=(
                "passed"
                if error_code is None
                else "failed"
            ),
            latency_ms=latency_ms,
            timeout_ms=request.timeout_ms,
            error_code=error_code,
            http_status=(
                decision.status_code
                if decision
                else None
            ),
            recoverable=(
                decision.recoverable
                if decision
                else False
            ),
            retry_after_seconds=(
                decision.retry_after_seconds
                if decision
                else None
            ),
            input_tokens=(
                usage.input_tokens
                if usage
                else None
            ),
            output_tokens=(
                usage.output_tokens
                if usage
                else None
            ),
            total_tokens=(
                usage.total_tokens
                if usage
                else None
            ),
            reasoning_tokens=(
                usage.reasoning_tokens
                if usage
                else None
            ),
        )

        return (
            result,
            provider_error,
            decision,
        )

    async def run(
        self,
        *,
        delay_seconds: float | None = None,
        model: str | None = None,
        role: AIConfigurationCode | None = None,
        case_code: str | None = None,
        continue_on_recoverable_error: bool | None = None,
    ) -> GeminiValidationReport:
        self._validate_environment()

        settings = self._settings

        delay = (
            settings.ai_validation_delay_seconds
            if delay_seconds is None
            else delay_seconds
        )

        if not 0 <= delay <= 300:
            raise AIConfigurationError(
                "Intervalo de validación inválido."
            )

        continue_on_error = (
            settings.ai_validation_continue_on_recoverable_error
            if continue_on_recoverable_error is None
            else continue_on_recoverable_error
        )

        configurations = await asyncio.to_thread(
            self._load_configurations,
        )

        cases = self._select_cases(
            configurations=configurations,
            model=model,
            role=role,
            case_code=case_code,
        )

        scope = self._resolve_scope(
            model=model,
            role=role,
            case_code=case_code,
        )

        run_id = uuid4()

        started_at = utc_now()

        budget = GeminiValidationBudget.from_settings(
            settings,
        )

        results: list[GeminiCaseResult] = []

        stop_reason: str | None = None

        next_delay = delay

        for index, case in enumerate(cases):
            configuration = configurations[case.role]

            if stop_reason is not None:
                results.append(
                    self._pending_result(
                        case=case,
                        configuration=configuration,
                        reason=stop_reason,
                    )
                )

                continue

            if index > 0:
                if not budget.can_wait(next_delay):
                    stop_reason = (
                        "validation_duration_exhausted"
                    )

                    results.append(
                        self._pending_result(
                            case=case,
                            configuration=configuration,
                            reason=stop_reason,
                        )
                    )

                    continue

                await asyncio.sleep(next_delay)

            next_delay = delay

            result, budget_stop = await self._run_case(
                run_id=run_id,
                case=case,
                configuration=configuration,
                budget=budget,
            )

            results.append(result)

            if budget_stop is not None:
                stop_reason = budget_stop
                continue

            if result.status != "failed":
                continue

            if not result.recoverable:
                stop_reason = (
                    "non_recoverable_validation_error"
                )

                continue

            if not continue_on_error:
                stop_reason = (
                    "recoverable_validation_error"
                )

                continue

            retry_after = result.retry_after_seconds

            if retry_after is not None:
                if (
                    retry_after
                    > settings.ai_validation_max_retry_after_seconds
                ):
                    stop_reason = (
                        "provider_retry_after_exceeded"
                    )

                    continue

                next_delay = max(
                    delay,
                    retry_after,
                )

            if result.http_status == 429:
                stop_reason = (
                    "provider_rate_limit_exhausted"
                )

        budget_summary = GeminiValidationBudgetSummary(
            max_calls=budget.max_calls,
            calls=budget.calls,
            max_output_tokens=budget.max_output_tokens,
            reserved_output_tokens=(
                budget.reserved_output_tokens
            ),
            max_model_time_ms=budget.max_model_time_ms,
            model_time_ms=budget.model_time_ms,
            max_duration_ms=budget.max_duration_ms,
            elapsed_ms=budget.elapsed_ms,
            retry_wait_ms=budget.retry_wait_ms,
        )

        return GeminiValidationReport(
            validation_id=run_id,
            version=VALIDATION_VERSION,
            started_at=started_at,
            finished_at=utc_now(),
            scope=scope,
            selected_model=model,
            selected_role=role,
            selected_case=case_code,
            stop_reason=stop_reason,
            results=tuple(results),
            budget=budget_summary,
        )

    @staticmethod
    def _resolve_scope(
        *,
        model: str | None,
        role: AIConfigurationCode | None,
        case_code: str | None,
    ) -> GeminiValidationScope:
        if model is not None:
            return "model"

        if role is not None:
            return "role"

        if case_code is not None:
            return "case"

        return "full"
