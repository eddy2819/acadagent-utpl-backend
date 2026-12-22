"""Versioned AI model configuration management."""

from datetime import timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.ai.configuration.registry import (
    get_ai_provider_registry,
)
from src.ai.configuration.validators import (
    REQUIRED_ROLE_CAPABILITIES,
    AIConfigurationValidator,
)
from src.ai.exceptions import (
    AIConfigurationError,
    AIConfigurationNotFoundError,
)
from src.enums import (
    AIConfigurationCode,
    AIExecutionMode,
    AIModelType,
    AIProvider,
)
from src.models.ai_configuration import AIConfiguration
from src.schemas.ai_configuration import (
    AIConfigurationRead,
    AIConfigurationRecord,
    ProviderVerification,
)
from src.schemas.ai_runtime import (
    AIRuntimeConfiguration,
    EmbeddingParameters,
    GenerationParameters,
)
from src.services.ai.audit import record_change
from src.services.ai.common import (
    ensure_published,
    lock_resource,
    next_version,
    utc_now,
)
from src.services.ai.provider_verification import runtime_fingerprint


class AIConfigurationService:
    def __init__(self, db: Session):
        self.db = db

        self.registry = get_ai_provider_registry()

        self.validator = AIConfigurationValidator(
            self.registry
        )

    def get(
        self,
        configuration_id: UUID,
    ) -> AIConfiguration:
        configuration = self.db.get(
            AIConfiguration,
            configuration_id,
        )

        if configuration is None:
            raise AIConfigurationNotFoundError(
                "Configuración de IA inexistente."
            )

        return configuration

    def get_version(
        self,
        code: AIConfigurationCode,
        version: int,
    ) -> AIConfiguration:
        statement = select(AIConfiguration).where(
            AIConfiguration.code == code.value,
            AIConfiguration.version == version,
        )

        configuration = self.db.scalar(statement)

        if configuration is None:
            raise AIConfigurationNotFoundError(
                f"No existe {code.value}, versión {version}."
            )

        return configuration

    def current(
        self,
        code: AIConfigurationCode,
    ) -> AIConfiguration:
        statement = (
            select(AIConfiguration)
            .where(
                AIConfiguration.code == code.value,
                AIConfiguration.published_at.is_not(None),
                AIConfiguration.published_at <= utc_now(),
            )
            .order_by(
                AIConfiguration.version.desc()
            )
            .limit(1)
        )

        configuration = self.db.scalar(statement)

        if configuration is None:
            raise AIConfigurationNotFoundError(
                f"No existe una configuración publicada "
                f"para {code.value}."
            )

        return configuration

    def list_configurations(
        self,
        *,
        code: AIConfigurationCode | None = None,
        published_only: bool = False,
        offset: int = 0,
        limit: int = 20,
    ) -> list[AIConfigurationRead]:
        statement = select(AIConfiguration)

        if code is not None:
            statement = statement.where(
                AIConfiguration.code == code.value
            )

        if published_only:
            statement = statement.where(
                AIConfiguration.published_at.is_not(None),
                AIConfiguration.published_at <= utc_now(),
            )

        statement = (
            statement
            .order_by(
                AIConfiguration.code,
                AIConfiguration.version.desc(),
            )
            .offset(offset)
            .limit(limit)
        )

        return [
            AIConfigurationRead.model_validate(row)
            for row in self.db.scalars(statement)
        ]

    def history(
        self,
        code: AIConfigurationCode,
        *,
        offset: int = 0,
        limit: int = 20,
    ) -> list[AIConfigurationRead]:
        return self.list_configurations(
            code=code,
            offset=offset,
            limit=limit,
        )

    def create_version(
        self,
        data: AIConfigurationRecord,
        *,
        actor_id: UUID | None = None,
    ) -> AIConfiguration:
        code = AIConfigurationCode(data.code)

        version = next_version(
            self.db,
            AIConfiguration,
            code.value,
        )

        configuration = AIConfiguration(
            code=code.value,
            version=version,
            mode=data.mode,
            provider=data.provider,
            model=data.model,
            model_version=data.model_version,
            parameters=data.parameters,
            timeout_ms=data.timeout_ms,
            max_retries=data.max_retries,
            published_at=None,
        )

        self.to_runtime(configuration)

        self.db.add(configuration)
        self.db.flush()

        record_change(self.db, actor_id, configuration, "configuration.created")
        return configuration

    def publish(
        self,
        configuration_id: UUID,
        *,
        verification: ProviderVerification | None = None,
        actor_id: UUID | None = None,
    ) -> AIConfiguration:
        configuration = self.get(configuration_id)

        lock_resource(
            self.db,
            f"ai_configurations:{configuration.code}",
        )

        self.db.refresh(
            configuration,
            with_for_update=True,
        )

        if configuration.published_at is not None:
            return configuration

        newer_version = self.db.scalar(
            select(AIConfiguration.id)
            .where(
                AIConfiguration.code == configuration.code,
                AIConfiguration.version > configuration.version,
                AIConfiguration.published_at.is_not(None),
            )
            .limit(1)
        )

        if newer_version is not None:
            raise AIConfigurationError("Ya existe una versión posterior publicada.")

        runtime = self.to_runtime(configuration, require_enabled=True)
        now = utc_now()
        if (
            verification is None
            or verification.provider != configuration.provider
            or verification.model != configuration.model
            or verification.fingerprint != runtime_fingerprint(runtime)
            or not timedelta(0) <= now - verification.checked_at <= timedelta(minutes=5)
            or (runtime.provider == AIProvider.OLLAMA and not verification.model_digest)
        ):
            raise AIConfigurationError(
                "Verificación del proveedor ausente, vencida o incompatible."
            )

        configuration.verification = verification.model_dump(mode="json")
        configuration.published_at = now

        self.db.flush()

        record_change(self.db, actor_id, configuration, "configuration.published")
        return configuration

    def to_runtime(
        self,
        configuration: AIConfiguration,
        *,
        require_enabled: bool = False,
    ) -> AIRuntimeConfiguration:
        code = AIConfigurationCode(
            configuration.code
        )

        provider = AIProvider(
            configuration.provider
        )

        mode = AIExecutionMode(
            configuration.mode
        )

        model_definition = self.registry.get_model(
            provider,
            configuration.model,
        )

        generation = None
        embedding = None

        if model_definition.model_type == AIModelType.EMBEDDING:
            embedding = EmbeddingParameters.model_validate(
                configuration.parameters
            )

        else:
            generation = GenerationParameters.model_validate(
                configuration.parameters
            )

        runtime = AIRuntimeConfiguration(
            code=code,
            version=configuration.version,
            provider=provider,
            mode=mode,
            model=configuration.model,
            model_version=configuration.model_version,
            model_type=model_definition.model_type,
            required_capabilities=(
                REQUIRED_ROLE_CAPABILITIES[code]
            ),
            timeout_ms=configuration.timeout_ms,
            max_retries=configuration.max_retries,
            generation=generation,
            embedding=embedding,
        )

        return self.validator.validate(
            runtime,
            require_enabled=require_enabled,
        )

    def resolve_published(
        self,
        configuration_id: UUID,
        *,
        require_enabled: bool = True,
    ) -> AIRuntimeConfiguration:
        configuration = self.get(
            configuration_id
        )

        ensure_published(
            configuration.published_at,
            "La configuración de IA",
        )

        return self.to_runtime(
            configuration,
            require_enabled=require_enabled,
        )
