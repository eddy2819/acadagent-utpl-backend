"""Transactional publication of validated Gemini configurations."""

import asyncio

from datetime import timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from src.ai.configuration.gemini_validation import (
    GEMINI_ROLES,
    VALIDATION_CASES,
    VALIDATION_VERSION,
)
from src.ai.exceptions import AIConfigurationError
from src.enums import AIConfigurationCode
from src.integrations.gemini_client import GeminiClient
from src.models.ai_configuration import AIConfiguration
from src.schemas.ai_configuration import ProviderVerification
from src.schemas.ai_gemini_validation import (
    GeminiPublicationResult,
    GeminiValidationReport,
)
from src.schemas.ai_runtime import AIRuntimeConfiguration
from src.services.ai.common import (
    lock_resource,
    utc_now,
)
from src.services.ai.configuration_service import (
    AIConfigurationService,
)
from src.services.ai.provider_verification import (
    runtime_fingerprint,
    verify_google,
)


class GeminiPublicationService:
    """Publish all validated roles in one transaction."""

    def __init__(
        self,
        *,
        sessions: sessionmaker[Session],
        client: GeminiClient,
    ):
        self._sessions = sessions
        self._client = client

    @staticmethod
    def validate_report(
        report: GeminiValidationReport,
    ) -> None:
        if report.version != VALIDATION_VERSION:
            raise AIConfigurationError(
                "Versión de validación incompatible."
            )

        if report.scope != "full":
            raise AIConfigurationError(
                "La publicación requiere una validación completa."
            )

        if any(
            value is not None
            for value in (
                report.selected_model,
                report.selected_role,
                report.selected_case,
            )
        ):
            raise AIConfigurationError(
                "No se permite publicar una validación filtrada."
            )

        if report.stop_reason is not None:
            raise AIConfigurationError(
                "La validación fue interrumpida."
            )

        if report.pending > 0:
            raise AIConfigurationError(
                "Existen validaciones pendientes."
            )

        if report.failed > 0:
            raise AIConfigurationError(
                "Existen validaciones fallidas."
            )

        if not report.successful:
            raise AIConfigurationError(
                "La validación no fue satisfactoria."
            )

        if not report.usage_complete:
            raise AIConfigurationError(
                "Faltan métricas de consumo de los resultados."
            )

        if report.finished_at < report.started_at:
            raise AIConfigurationError(
                "El intervalo de validación es inválido."
            )

        age = utc_now() - report.finished_at

        if not (
            timedelta(0)
            <= age
            <= timedelta(minutes=15)
        ):
            raise AIConfigurationError(
                "La validación ha expirado."
            )

        expected = {
            (case.code, case.role)
            for case in VALIDATION_CASES
        }

        received = {
            (result.case_code, result.role)
            for result in report.results
        }

        if (
            received != expected
            or len(report.results) != len(expected)
        ):
            raise AIConfigurationError(
                "La validación está incompleta o duplicada."
            )

        for result in report.results:
            if result.status != "passed":
                raise AIConfigurationError(
                    "Existe un resultado no aprobado."
                )

            if result.error_code is not None:
                raise AIConfigurationError(
                    "Existe un error pendiente en la validación."
                )

            if result.attempts < 1:
                raise AIConfigurationError(
                    "Existe un caso sin intentos registrados."
                )

            if result.pending_reason is not None:
                raise AIConfigurationError(
                    "Existe un caso pendiente de ejecución."
                )

            if result.attempt_history:
                if len(result.attempt_history) != result.attempts:
                    raise AIConfigurationError(
                        "El historial de intentos es inconsistente."
                    )

                last_attempt = result.attempt_history[-1]

                if (
                    last_attempt.status != "passed"
                    or last_attempt.error_code is not None
                ):
                    raise AIConfigurationError(
                        "El último intento no fue satisfactorio."
                    )

        if report.budget is not None:
            budget = report.budget

            if budget.calls != report.total_attempts:
                raise AIConfigurationError(
                    "La cantidad de llamadas es inconsistente."
                )

            if budget.calls > budget.max_calls:
                raise AIConfigurationError(
                    "Se excedió el presupuesto de llamadas."
                )

            if (
                budget.reserved_output_tokens
                > budget.max_output_tokens
            ):
                raise AIConfigurationError(
                    "Se excedió el presupuesto de tokens."
                )

            if (
                budget.model_time_ms
                > budget.max_model_time_ms
            ):
                raise AIConfigurationError(
                    "Se excedió el presupuesto de tiempo."
                )

            if budget.elapsed_ms > budget.max_duration_ms:
                raise AIConfigurationError(
                    "Se excedió la duración máxima."
                )

    def _load_validated(
        self,
        report: GeminiValidationReport,
    ) -> dict[
        AIConfigurationCode,
        tuple[UUID, AIRuntimeConfiguration],
    ]:
        configurations = {}

        with self._sessions() as db:
            service = AIConfigurationService(db)

            for role in sorted(GEMINI_ROLES):
                results = [item for item in report.results if item.role == role]

                first = results[0]

                row = service.get(first.configuration_id)

                runtime = service.to_runtime(
                    row,
                    require_enabled=True,
                )

                fingerprint = runtime_fingerprint(runtime)

                if runtime.code != role:
                    raise AIConfigurationError("El rol validado no coincide.")

                for item in results:
                    if (
                        item.configuration_id != row.id
                        or item.model != runtime.model
                        or item.configuration_version != runtime.version
                        or item.configuration_fingerprint != fingerprint
                    ):
                        raise AIConfigurationError(
                            "La configuración cambió después de la validación."
                        )

                configurations[role] = (
                    row.id,
                    runtime,
                )

        return configurations

    def _publish_transaction(
        self,
        report: GeminiValidationReport,
        configurations: dict[
            AIConfigurationCode,
            tuple[UUID, AIRuntimeConfiguration],
        ],
        verifications: dict[
            AIConfigurationCode,
            ProviderVerification,
        ],
    ) -> tuple[GeminiPublicationResult, ...]:
        publications = []

        self.validate_report(report)

        with self._sessions.begin() as db:
            service = AIConfigurationService(db)

            for role in sorted(GEMINI_ROLES):
                lock_resource(
                    db,
                    f"ai_configurations:{role.value}",
                )

                configuration_id, runtime = configurations[role]

                latest = db.scalar(
                    select(AIConfiguration)
                    .where(AIConfiguration.code == role.value)
                    .order_by(AIConfiguration.version.desc())
                    .limit(1)
                    .with_for_update()
                )

                if latest is None or latest.id != configuration_id:
                    raise AIConfigurationError(f"Existe otra versión de {role.value}.")

                current_runtime = service.to_runtime(
                    latest,
                    require_enabled=True,
                )

                if runtime_fingerprint(current_runtime) != runtime_fingerprint(runtime):
                    raise AIConfigurationError("La configuración fue modificada.")

                already_published = latest.published_at is not None

                row = service.publish(
                    latest.id,
                    verification=verifications[role],
                )

                if row.published_at is None:
                    raise AIConfigurationError("La publicación no se completó.")

                publications.append(
                    GeminiPublicationResult(
                        role=role,
                        configuration_id=row.id,
                        version=row.version,
                        model=row.model,
                        status=(
                            "already_published" if already_published else "published"
                        ),
                        published_at=row.published_at,
                    )
                )

        return tuple(publications)

    async def publish(
        self,
        report: GeminiValidationReport,
    ) -> tuple[GeminiPublicationResult, ...]:
        self.validate_report(report)

        configurations = await asyncio.to_thread(
            self._load_validated,
            report,
        )

        verifications = {}

        for role in sorted(GEMINI_ROLES):
            _, runtime = configurations[role]

            verification = await verify_google(
                runtime,
                self._client,
            )

            verifications[role] = verification

        return await asyncio.to_thread(
            self._publish_transaction,
            report,
            configurations,
            verifications,
        )
