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
    VALIDATION_TIMEOUT_MS,
    VALIDATION_VERSION,
    GeminiValidationCase,
)
from src.ai.configuration.settings import AISettings
from src.ai.exceptions import (
    AIConfigurationError,
    AIError,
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
    GeminiValidationReport,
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

    @staticmethod
    def _build_request(
        *,
        run_id: UUID,
        case: GeminiValidationCase,
        configuration: ValidationConfiguration,
    ) -> GenerationRequest:
        runtime = configuration.runtime

        if runtime.generation is None:
            raise AIConfigurationError("Faltan parámetros generativos.")

        # Identificadores efímeros de diagnóstico.
        # No representan ejecuciones académicas persistidas.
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
                runtime.generation.max_output_tokens,
                VALIDATION_MAX_OUTPUT_TOKENS,
            ),
            temperature=runtime.generation.temperature,
            timeout_ms=min(
                runtime.timeout_ms,
                VALIDATION_TIMEOUT_MS,
            ),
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

    async def _run_case(
        self,
        *,
        run_id: UUID,
        case: GeminiValidationCase,
        configuration: ValidationConfiguration,
    ) -> GeminiCaseResult:
        runtime = configuration.runtime

        request = self._build_request(
            run_id=run_id,
            case=case,
            configuration=configuration,
        )

        started = perf_counter()

        response = None
        error_code = None
        attempts = 0

        try:
            async with asyncio.timeout(request.timeout_ms / 1000):
                response = await self._provider.generate_structured(request)

            attempts = response.attempts

            if response.provider != request.provider or response.model != request.model:
                error_code = "unexpected_provider_or_model"

            else:
                error_code = self.validate_result(
                    case,
                    response,
                )

        except TimeoutError:
            error_code = "validation_timeout"
            attempts = 1

        except AIError as error:
            error_code = error.code

            attempts = getattr(
                error,
                "attempts",
                1,
            )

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

        elapsed_ms = int((perf_counter() - started) * 1000)

        usage = response.usage if response is not None else None

        return GeminiCaseResult(
            case_code=case.code,
            role=case.role,
            configuration_id=configuration.id,
            configuration_version=runtime.version,
            configuration_fingerprint=(runtime_fingerprint(runtime)),
            model=runtime.model,
            status=("passed" if error_code is None else "failed"),
            latency_ms=elapsed_ms,
            attempts=attempts,
            input_tokens=(usage.input_tokens if usage else None),
            output_tokens=(usage.output_tokens if usage else None),
            total_tokens=(usage.total_tokens if usage else None),
            reasoning_tokens=(usage.reasoning_tokens if usage else None),
            error_code=error_code,
        )

    async def run(
        self,
        *,
        delay_seconds: float = 5,
    ) -> GeminiValidationReport:
        self._validate_environment()

        if not 0 <= delay_seconds <= 300:
            raise AIConfigurationError("Intervalo de validación inválido.")

        configurations = await asyncio.to_thread(self._load_configurations)

        limits = self._settings.execution_limits()

        if len(VALIDATION_CASES) > limits.max_calls:
            raise AIConfigurationError("La validación supera el límite de llamadas.")

        reserved_tokens = sum(
            min(
                (
                    generation.max_output_tokens
                    if (generation := configurations[case.role].runtime.generation)
                    is not None
                    else VALIDATION_MAX_OUTPUT_TOKENS
                ),
                VALIDATION_MAX_OUTPUT_TOKENS,
            )
            for case in VALIDATION_CASES
        )

        if reserved_tokens > limits.max_output_tokens:
            raise AIConfigurationError("La validación supera el presupuesto de tokens.")

        run_id = uuid4()
        started_at = utc_now()

        results: list[GeminiCaseResult] = []

        used_time_ms = 0

        for index, case in enumerate(VALIDATION_CASES):
            configuration = configurations[case.role]

            reserved_time = min(
                configuration.runtime.timeout_ms,
                VALIDATION_TIMEOUT_MS,
            )

            if used_time_ms + reserved_time > limits.max_model_time_ms:
                break

            if index:
                await asyncio.sleep(delay_seconds)

            result = await self._run_case(
                run_id=run_id,
                case=case,
                configuration=configuration,
            )

            results.append(result)

            used_time_ms += result.latency_ms

            # Evita consumir más cuota después de un fallo.
            if result.status == "failed":
                break

        return GeminiValidationReport(
            validation_id=run_id,
            version=VALIDATION_VERSION,
            started_at=started_at,
            finished_at=utc_now(),
            results=tuple(results),
        )
