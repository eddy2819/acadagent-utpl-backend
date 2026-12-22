"""Ollama availability and model verification services."""

from datetime import UTC, datetime
from time import perf_counter
from typing import Any, Literal, TypeVar

from pydantic import BaseModel, ValidationError

from src.ai.configuration.settings import AISettings
from src.ai.exceptions import (
    AIProviderDisabledError,
    AIProviderError,
    AIProviderModelError,
    AIUnsupportedCapabilityError,
    OllamaInvalidResponseError,
    OllamaModelNotInstalledError,
    OllamaTimeoutError,
    OllamaUnavailableError,
)
from src.integrations.ollama_client import OllamaClient
from src.schemas.ai_ollama import (
    OllamaHealthStatus,
    OllamaInstalledModel,
    OllamaModelInformation,
    OllamaModelsResponse,
    OllamaModelVerification,
    OllamaRunningModelsResponse,
    OllamaVerificationReport,
    OllamaVersionResponse,
)

OllamaModelRole = Literal[
    "document_extraction",
    "embeddings",
]

T = TypeVar(
    "T",
    bound=BaseModel,
)


class OllamaService:
    def __init__(
        self,
        *,
        client: OllamaClient,
        settings: AISettings,
    ):
        self._client = client

        self._settings = settings

    @staticmethod
    def _validate_response(
        schema: type[T],
        payload: dict[str, Any],
    ) -> T:
        try:
            return schema.model_validate(
                payload
            )

        except ValidationError:
            raise OllamaInvalidResponseError(
                "La respuesta de Ollama no cumple "
                "el contrato esperado."
            ) from None

    @staticmethod
    def _elapsed_ms(
        started: float,
    ) -> int:
        return int(
            (perf_counter() - started)
            * 1000
        )

    async def get_version(
        self,
    ) -> OllamaVersionResponse:
        payload = await self._client.version()

        return self._validate_response(
            OllamaVersionResponse,
            payload,
        )

    async def health(
        self,
    ) -> OllamaHealthStatus:
        settings = self._settings

        if not settings.ollama_enabled:
            return OllamaHealthStatus(
                enabled=False,
                configured=settings.ollama_configured,
                available=False,
                status="disabled",
                checked_at=datetime.now(UTC),
            )

        started = perf_counter()

        try:
            version = await self.get_version()

        except AIProviderError as error:
            if isinstance(
                error,
                OllamaTimeoutError,
            ):
                status = "timeout"

            elif isinstance(
                error,
                OllamaInvalidResponseError,
            ):
                status = "invalid_response"

            else:
                status = "unavailable"

            return OllamaHealthStatus(
                enabled=True,
                configured=settings.ollama_configured,
                available=False,
                status=status,
                latency_ms=self._elapsed_ms(
                    started
                ),
                error_code=error.code,
                checked_at=datetime.now(UTC),
            )

        return OllamaHealthStatus(
            enabled=True,
            configured=settings.ollama_configured,
            available=True,
            status="available",
            version=version.version,
            latency_ms=self._elapsed_ms(
                started
            ),
            checked_at=datetime.now(UTC),
        )
    async def list_models(
        self,
    ) -> OllamaModelsResponse:
        payload = await self._client.list_models()

        return self._validate_response(
            OllamaModelsResponse,
            payload,
        )

    async def get_model_information(
        self,
        model: str,
    ) -> OllamaModelInformation:
        payload = await self._client.show_model(
            model
        )

        return self._validate_response(
            OllamaModelInformation,
            payload,
        )

    async def list_running_models(
        self,
    ) -> OllamaRunningModelsResponse:
        payload = await self._client.running_models()

        return self._validate_response(
            OllamaRunningModelsResponse,
            payload,
        )

    @staticmethod
    def _normalize_model_name(
        model: str,
    ) -> str:
        normalized = model.strip()

        final_component = normalized.rsplit(
            "/",
            maxsplit=1,
        )[-1]

        if ":" not in final_component:
            return f"{normalized}:latest"

        return normalized

    @classmethod
    def _index_models(
        cls,
        models: list[OllamaInstalledModel],
    ) -> dict[str, OllamaInstalledModel]:
        indexed = {}

        for model in models:
            name = cls._normalize_model_name(
                model.name
            )

            if name in indexed:
                raise OllamaInvalidResponseError(
                    "Ollama devolvió nombres de modelos duplicados."
                )

            indexed[name] = model

        return indexed

    async def is_model_installed(
        self,
        model: str,
    ) -> bool:
        response = await self.list_models()

        indexed = self._index_models(
            response.models
        )

        return (
            self._normalize_model_name(model)
            in indexed
        )

    def _expected_models(
        self,
    ) -> tuple[
        tuple[OllamaModelRole, str, bool],
        ...,
    ]:
        settings = self._settings

        return (
            (
                "document_extraction",
                settings.ollama_chat_model,
                settings.ollama_require_chat_model,
            ),
            (
                "embeddings",
                settings.ollama_embedding_model,
                settings.ollama_require_embedding_model,
            ),
        )

    @staticmethod
    def _required_capability(
        role: OllamaModelRole,
    ) -> str:
        if role == "embeddings":
            return "embedding"

        return "completion"

    async def _verify_model(
        self,
        *,
        role: OllamaModelRole,
        expected_model: str,
        required: bool,
        installed_models: dict[
            str,
            OllamaInstalledModel,
        ],
    ) -> OllamaModelVerification:
        normalized = self._normalize_model_name(
            expected_model
        )

        installed = installed_models.get(
            normalized
        )

        if installed is None:
            return OllamaModelVerification(
                role=role,
                expected_model=expected_model,
                required=required,
                installed=False,
                compatible=None,
                error_code="ollama_model_not_installed",
            )

        details = installed.details

        try:
            information = await self.get_model_information(
                installed.name
            )

        except AIProviderError as error:
            return OllamaModelVerification(
                role=role,
                expected_model=expected_model,
                required=required,
                installed=True,
                compatible=None,
                digest=installed.digest,
                size_bytes=installed.size,
                parameter_size=(
                    details.parameter_size
                    if details
                    else None
                ),
                quantization_level=(
                    details.quantization_level
                    if details
                    else None
                ),
                error_code=error.code,
            )

        capabilities = information.capabilities

        required_capability = (
            self._required_capability(role)
        )

        compatible = (
            required_capability in capabilities
            if capabilities is not None
            else None
        )

        if information.details is not None:
            details = information.details

        error_code = None

        if compatible is False:
            error_code = "ollama_incompatible_model"

        elif compatible is None:
            error_code = "ollama_capabilities_unknown"

        return OllamaModelVerification(
            role=role,
            expected_model=expected_model,
            required=required,
            installed=True,
            compatible=compatible,
            digest=installed.digest,
            size_bytes=installed.size,
            parameter_size=(
                details.parameter_size
                if details
                else None
            ),
            quantization_level=(
                details.quantization_level
                if details
                else None
            ),
            capabilities=capabilities or [],
            error_code=error_code,
        )

    async def verify_models(
        self,
    ) -> OllamaVerificationReport:
        health = await self.health()

        if not health.enabled:
            return OllamaVerificationReport(
                status="disabled",
                ready=False,
                health=health,
                checked_at=datetime.now(UTC),
            )

        if not health.available:
            return OllamaVerificationReport(
                status="unavailable",
                ready=False,
                health=health,
                error_code=health.error_code,
                checked_at=datetime.now(UTC),
            )

        if not self._settings.ollama_verify_models:
            return OllamaVerificationReport(
                status="verification_disabled",
                ready=False,
                health=health,
                checked_at=datetime.now(UTC),
            )

        try:
            response = await self.list_models()

            installed_models = self._index_models(
                response.models
            )

        except AIProviderError as error:
            return OllamaVerificationReport(
                status="verification_failed",
                ready=False,
                health=health,
                error_code=error.code,
                checked_at=datetime.now(UTC),
            )

        verifications = []

        for role, model, required in self._expected_models():
            verification = await self._verify_model(
                role=role,
                expected_model=model,
                required=required,
                installed_models=installed_models,
            )

            verifications.append(
                verification
            )

        missing_models = [
            item.expected_model
            for item in verifications
            if item.required
            and item.installed is False
        ]

        incompatible_models = [
            item.expected_model
            for item in verifications
            if item.required
            and item.compatible is False
        ]

        unverified_models = [
            item.expected_model
            for item in verifications
            if item.required
            and item.installed is True
            and item.compatible is None
        ]

        if missing_models:
            status = "missing_models"

        elif incompatible_models:
            status = "incompatible_models"

        elif unverified_models:
            status = "verification_failed"

        else:
            status = "ready"

        return OllamaVerificationReport(
            status=status,
            ready=status == "ready",
            health=health,
            installed_models=sorted(
                installed_models.keys()
            ),
            missing_models=missing_models,
            models=verifications,
            checked_at=datetime.now(UTC),
        )
    async def ensure_embedding_model(self) -> None:
        info = await self.get_model_information(self._settings.ollama_embedding_model)
        if "embedding" not in (info.capabilities or []):
            raise AIUnsupportedCapabilityError(
                "El modelo local no declara capacidad de embeddings."
            )

    async def ensure_chat_model(self) -> None:
        """Verify only the model needed for document extraction."""
        info = await self.get_model_information(self._settings.ollama_chat_model)
        if "completion" not in (info.capabilities or []):
            raise AIUnsupportedCapabilityError(
                "El modelo local no declara capacidad de generación de texto."
            )

    async def ensure_ready(
        self,
    ) -> OllamaVerificationReport:
        report = await self.verify_models()

        if report.ready:
            return report

        if report.status == "disabled":
            raise AIProviderDisabledError(
                "El procesamiento local con Ollama "
                "está deshabilitado."
            )

        if report.status == "missing_models":
            raise OllamaModelNotInstalledError(
                "Faltan modelos locales obligatorios."
            )

        if report.status == "incompatible_models":
            raise AIProviderModelError(
                "Los modelos instalados no cumplen "
                "las capacidades requeridas."
            )

        if report.status == "verification_disabled":
            raise AIProviderDisabledError(
                "La verificación de modelos "
                "está deshabilitada."
            )

        raise OllamaUnavailableError(
            "No se pudo verificar la disponibilidad "
            "completa de Ollama."
        )
