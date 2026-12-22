"""Central academic AI generation service."""

import asyncio
from time import perf_counter

from src.ai.exceptions import (
    AIError,
    AIProviderResponseError,
    AITraceabilityError,
)
from src.ai.providers.factory import (
    GenerativeProviderFactory,
)
from src.schemas.ai_execution import (
    AIGenerationCommand,
    AIGenerationResult,
)
from src.schemas.ai_generation import GenerationResponse
from src.services.ai.execution_service import (
    AIExecutionService,
)
from src.services.ai.model_call_service import (
    AIModelCallService,
)
from src.services.ai.output_validation_service import (
    AIOutputValidationService,
)


class AIGenerationService:
    def __init__(
        self,
        *,
        providers: GenerativeProviderFactory,
        executions: AIExecutionService,
        calls: AIModelCallService,
        validations: AIOutputValidationService,
    ):
        self._providers = providers
        self._executions = executions
        self._calls = calls
        self._validations = validations

    async def generate(
        self,
        command: AIGenerationCommand,
    ) -> AIGenerationResult:
        prepared = await asyncio.to_thread(
            self._executions.prepare,
            command,
        )

        started = perf_counter()

        response = None

        try:
            provider = self._providers.get(
                prepared.request.provider
            )

            response = await provider.generate(
                prepared.request
            )

            self._validations.validate(
                prepared=prepared,
                response=response,
            )

        except asyncio.CancelledError:
            await asyncio.shield(
                asyncio.to_thread(
                    self._calls.fail,
                    prepared=prepared,
                    error_code="ai_generation_cancelled",
                    latency_ms=self._elapsed_ms(started),
                    response=response,
                    cancelled=True,
                )
            )

            raise

        except AIError as error:
            error_response = getattr(
                error,
                "response",
                None,
            )

            if (
                response is None
                and isinstance(
                    error_response,
                    GenerationResponse,
                )
            ):
                response = error_response

            await asyncio.to_thread(
                self._calls.fail,
                prepared=prepared,
                error_code=error.code,
                latency_ms=self._elapsed_ms(started),
                response=response,
                attempts=getattr(
                    error,
                    "attempts",
                    None,
                ),
                invalid_output=(
                    response is not None
                    or isinstance(
                        error,
                        AIProviderResponseError,
                    )
                ),
            )

            raise

        except Exception:
            await asyncio.to_thread(
                self._calls.fail,
                prepared=prepared,
                error_code="ai_unexpected_error",
                latency_ms=self._elapsed_ms(started),
                response=response,
            )

            raise AIProviderResponseError(
                "Ocurrió un error inesperado "
                "durante la generación."
            ) from None

        try:
            review = await asyncio.to_thread(
                self._calls.complete,
                prepared=prepared,
                response=response,
            )

        except Exception:
            raise AITraceabilityError(
                "No se pudo registrar el resultado "
                "de la generación."
            ) from None

        return AIGenerationResult(
            execution_id=prepared.request.execution_id,
            step_id=prepared.step_id,
            routing_decision_id=prepared.routing_decision_id,
            model_call_id=prepared.model_call_id,
            response=response,
            output_valid=True,
            review=review,
        )

    @staticmethod
    def _elapsed_ms(
        started: float,
    ) -> int:
        return int(
            (perf_counter() - started) * 1000
        )
