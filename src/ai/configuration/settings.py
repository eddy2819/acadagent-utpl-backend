"""Environment settings for artificial intelligence services."""

from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import (
    Field,
    SecretStr,
    StringConstraints,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings

from src.schemas.ai_supervision import (
    AISupervisionConfiguration,
    CorrectionLimit,
    ExecutionLimits,
)

ModelName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=150,
        pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._:/-]*$",
    ),
]


VersionName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=50,
    ),
]


TimeoutMilliseconds = Annotated[
    int,
    Field(
        ge=1000,
        le=600000,
    ),
]


OutputTokenLimit = Annotated[
    int,
    Field(
        ge=1,
        le=131072,
    ),
]


class AISettings(BaseSettings):
    @field_validator("ollama_url")
    @classmethod
    def validate_ollama_url(
        cls,
        value: str,
    ) -> str:
        normalized = value.strip().rstrip("/")

        try:
            parsed = urlsplit(normalized)

            port = parsed.port

        except ValueError:
            raise ValueError(
                "OLLAMA_URL contiene una dirección inválida."
            ) from None

        if parsed.scheme != "http":
            raise ValueError(
                "OLLAMA_URL debe utilizar HTTP "
                "para la infraestructura local configurada."
            )

        allowed_hosts = {
            "localhost",
            "127.0.0.1",
            "::1",
            "ollama",
        }

        if parsed.hostname not in allowed_hosts:
            raise ValueError(
                "OLLAMA_URL debe apuntar a una instancia "
                "local autorizada."
            )

        if parsed.username is not None:
            raise ValueError(
                "OLLAMA_URL no admite credenciales."
            )

        if parsed.password is not None:
            raise ValueError(
                "OLLAMA_URL no admite contraseñas."
            )

        if parsed.path not in {"", "/"}:
            raise ValueError(
                "OLLAMA_URL debe contener únicamente "
                "la dirección base del servidor."
            )

        if parsed.query or parsed.fragment:
            raise ValueError(
                "OLLAMA_URL no admite parámetros adicionales."
            )

        if port is not None and not 1 <= port <= 65535:
            raise ValueError(
                "El puerto de Ollama es inválido."
            )

        return normalized
    # ------------------------------------------------------
    # General configuration
    # ------------------------------------------------------

    ai_enabled: bool = False

    ai_cloud_enabled: bool = False

    ai_local_enabled: bool = True

    ai_default_timeout_ms: TimeoutMilliseconds = 120000

    ai_max_retries: int = Field(
        default=2,
        ge=0,
        le=10,
    )

    ai_max_concurrent_requests: int = Field(
        default=4,
        ge=1,
        le=100,
    )

        # ------------------------------------------------------
    # Execution deadlines
    # ------------------------------------------------------

    ai_queue_timeout_ms: int = Field(
        default=15000,
        ge=1000,
        le=300000,
    )

    ai_execution_timeout_ms: int = Field(
        default=300000,
        ge=1000,
        le=1800000,
    )

    # ------------------------------------------------------
    # Retry configuration
    # ------------------------------------------------------

    ai_retry_initial_delay_ms: int = Field(
        default=1000,
        ge=100,
        le=60000,
    )

    ai_retry_max_delay_ms: int = Field(
        default=15000,
        ge=100,
        le=300000,
    )

    ai_retry_multiplier: float = Field(
        default=2.0,
        ge=1.0,
        le=10.0,
        allow_inf_nan=False,
    )

        # ------------------------------------------------------
    # Gemini operational validation
    # ------------------------------------------------------

    ai_validation_max_retries: int = Field(
        default=2,
        ge=0,
        le=5,
    )

    ai_validation_delay_seconds: float = Field(
        default=15.0,
        ge=0,
        le=300,
        allow_inf_nan=False,
    )

    ai_validation_continue_on_recoverable_error: bool = True

    ai_validation_retry_timeouts: bool = False

    ai_validation_retry_connections: bool = False

    ai_validation_max_retry_after_seconds: float = Field(
        default=120.0,
        ge=1,
        le=600,
        allow_inf_nan=False,
    )

    ai_validation_max_duration_ms: int = Field(
        default=1800000,
        ge=1000,
        le=7200000,
    )

    # ------------------------------------------------------
    # Gemini validation timeouts by institutional role
    # ------------------------------------------------------

    ai_validation_orchestrator_timeout_ms: TimeoutMilliseconds = (
        120000
    )

    ai_validation_reviewer_timeout_ms: TimeoutMilliseconds = (
        180000
    )

    ai_validation_final_reviewer_timeout_ms: TimeoutMilliseconds = (
        240000
    )

    ai_validation_homologation_timeout_ms: TimeoutMilliseconds = (
        180000
    )

    ai_validation_tic_timeout_ms: TimeoutMilliseconds = (
        180000
    )

    ai_workflow_version: VersionName = "1.0.0"

    # ------------------------------------------------------
    # Google Gemini
    # ------------------------------------------------------

    gemini_api_version: Literal["v1", "v1beta"] = "v1"

    gemini_api_key: SecretStr | None = Field(
        default=None,
        repr=False,
        exclude=True,
    )

        # ------------------------------------------------------
    # Ollama - connection
    # ------------------------------------------------------

    ollama_url: str

    ollama_chat_model: ModelName

    ollama_embedding_model: ModelName

    ollama_connect_timeout_ms: TimeoutMilliseconds = 5000

    ollama_read_timeout_ms: TimeoutMilliseconds = 180000

    ollama_write_timeout_ms: TimeoutMilliseconds = 30000

    ollama_pool_timeout_ms: TimeoutMilliseconds = 15000

    ollama_health_timeout_ms: TimeoutMilliseconds = 5000

    ollama_max_connections: int = Field(
        default=10,
        ge=1,
        le=100,
    )

    ollama_max_keepalive_connections: int = Field(
        default=5,
        ge=0,
        le=100,
    )

    ollama_keepalive_expiry_seconds: int = Field(
        default=30,
        ge=1,
        le=3600,
    )

    # ------------------------------------------------------
    # Ollama - local generation
    # ------------------------------------------------------

    ollama_keep_alive: str = Field(
        default="5m",
        pattern=r"^(0|[1-9]\d*[smh])$",
        max_length=10,
    )

    ollama_num_ctx: int = Field(
        default=8192,
        ge=1024,
        le=262144,
    )

    ollama_temperature: float = Field(
        default=0.1,
        ge=0,
        le=2,
        allow_inf_nan=False,
    )

    ollama_think: bool = False

    ollama_max_concurrent_requests: int = Field(
        default=1,
        ge=1,
        le=16,
    )

    ollama_max_input_tokens: int = Field(
        default=6000,
        ge=256,
        le=262144,
    )

    # ------------------------------------------------------
    # Ollama - model verification
    # ------------------------------------------------------

    ollama_verify_models: bool = True

    ollama_require_chat_model: bool = True

    ollama_require_embedding_model: bool = True

    # ------------------------------------------------------
    # Vector database
    # ------------------------------------------------------

    chroma_url: str

    # ------------------------------------------------------
    # Orchestrator
    # ------------------------------------------------------

    ai_orchestrator_provider: Literal[
        "google",
    ] = "google"

    ai_orchestrator_model: ModelName = (
        "gemini-3.5-flash-lite"
    )

    ai_orchestrator_timeout_ms: TimeoutMilliseconds = (
        30000
    )

    ai_orchestrator_max_output_tokens: OutputTokenLimit = (
        2048
    )

    # ------------------------------------------------------
    # Academic review and final report
    # ------------------------------------------------------

    ai_orchestrator_review_provider: Literal["google"] = "google"
    ai_orchestrator_review_model: ModelName = "gemini-3.8-flash"
    ai_orchestrator_review_timeout_ms: TimeoutMilliseconds = 120000
    ai_orchestrator_review_max_output_tokens: OutputTokenLimit = 4096

    ai_orchestrator_final_review_provider: Literal["google"] = "google"
    ai_orchestrator_final_review_model: ModelName = "gemini-3.8-flash"
    ai_orchestrator_final_review_timeout_ms: TimeoutMilliseconds = 120000
    ai_orchestrator_final_review_max_output_tokens: OutputTokenLimit = 8192

    # ------------------------------------------------------
    # Course equivalency
    # ------------------------------------------------------

    ai_homologation_provider: Literal[
        "google",
    ] = "google"

    ai_homologation_model: ModelName = (
        "gemini-3.8-flash"
    )

    ai_homologation_timeout_ms: TimeoutMilliseconds = (
        120000
    )

    ai_homologation_max_output_tokens: OutputTokenLimit = (
        8192
    )

    # ------------------------------------------------------
    # TIC validation
    # ------------------------------------------------------

    ai_tic_provider: Literal[
        "google",
    ] = "google"

    ai_tic_model: ModelName = (
        "gemini-3.8-flash"
    )

    ai_tic_timeout_ms: TimeoutMilliseconds = 120000

    ai_tic_max_output_tokens: OutputTokenLimit = 8192

    # ------------------------------------------------------
    # Document processing
    # ------------------------------------------------------

    ai_document_provider: Literal[
        "ollama",
    ] = "ollama"

    ai_document_timeout_ms: TimeoutMilliseconds = 180000

    ai_document_max_output_tokens: OutputTokenLimit = 4096

    # ------------------------------------------------------
    # Embeddings
    # ------------------------------------------------------

    ai_embedding_provider: Literal[
        "ollama",
    ] = "ollama"

    ai_embedding_timeout_ms: TimeoutMilliseconds = 60000

    ai_embedding_batch_size: int = Field(
        default=16,
        ge=1,
        le=256,
    )

    # ------------------------------------------------------
    # Retrieval augmented generation
    # ------------------------------------------------------

    rag_enabled: bool = False

    rag_top_k: int = Field(
        default=8,
        ge=1,
        le=100,
    )

    rag_chunk_size: int = Field(
        default=700,
        ge=50,
        le=8192,
    )

    rag_chunk_overlap: int = Field(
        default=100,
        ge=0,
        le=4096,
    )

    rag_preprocessing_version: VersionName = "1.0.0"

    # ------------------------------------------------------
    # Privacy and governance
    # ------------------------------------------------------

    ai_anonymize_inputs: bool = True

    ai_require_evidence: bool = True

    ai_require_human_review: bool = True

    ai_max_calls_per_execution: int = Field(default=64, ge=1, le=10000)
    ai_max_output_tokens_per_execution: int = Field(default=131072, ge=1)
    ai_max_model_time_ms_per_execution: int = Field(default=1800000, ge=1000)

    def execution_limits(self) -> ExecutionLimits:
        return ExecutionLimits(
            max_calls=self.ai_max_calls_per_execution,
            max_output_tokens=self.ai_max_output_tokens_per_execution,
            max_model_time_ms=self.ai_max_model_time_ms_per_execution,
        )

    ai_supervision_enabled: bool = True
    ai_review_enabled: bool = True
    ai_review_each_agent_output: bool = True
    ai_final_review_enabled: bool = True
    ai_max_correction_cycles: CorrectionLimit = 3
    ai_verify_citations: bool = True
    ai_check_consistency: bool = True
    ai_check_completeness: bool = True
    ai_require_traceable_evidence: bool = True
    ai_escalate_on_review_failure: bool = True
    ai_allow_automatic_final_decision: bool = False

    def supervision(self) -> AISupervisionConfiguration:
        if self.ai_allow_automatic_final_decision:
            raise ValueError("La decisión académica final no puede automatizarse.")
        return AISupervisionConfiguration(
            enabled=self.ai_supervision_enabled,
            review_enabled=self.ai_review_enabled,
            review_each_agent_output=self.ai_review_each_agent_output,
            final_review_enabled=self.ai_final_review_enabled,
            max_correction_cycles=self.ai_max_correction_cycles,
            verify_citations=self.ai_verify_citations,
            check_consistency=self.ai_check_consistency,
            check_completeness=self.ai_check_completeness,
            require_traceable_evidence=self.ai_require_traceable_evidence,
            escalate_on_review_failure=self.ai_escalate_on_review_failure,
            allow_automatic_final_decision=False,
        )

    # ------------------------------------------------------
    # Observability
    # ------------------------------------------------------

    ai_track_usage: bool = True

    ai_track_costs: bool = True

    ai_pricing_tier: Literal[
        "free",
        "standard",
        "unconfigured",
    ] = "unconfigured"

    ai_diagnostics_max_days: int = Field(
        default=90,
        ge=1,
        le=365,
    )

    # ------------------------------------------------------
    # Validation
    # ------------------------------------------------------

    @model_validator(mode="after")

    def validate_ai_configuration(self):
        supervision = self.supervision()
        if not self.ai_require_human_review:
            raise ValueError("La decisión académica final requiere revisión humana.")
        if supervision.require_traceable_evidence and not self.ai_require_evidence:
            raise ValueError("La trazabilidad requiere AI_REQUIRE_EVIDENCE=true.")

        if self.ai_enabled and not (
            self.ai_cloud_enabled
            or self.ai_local_enabled
        ):
            raise ValueError(
                "La inteligencia artificial requiere "
                "al menos un modo de ejecución habilitado."
            )

        if self.ai_cloud_enabled:
            if not self.has_gemini_credentials:
                raise ValueError(
                    "GEMINI_API_KEY es obligatoria cuando "
                    "AI_CLOUD_ENABLED está habilitado."
                )

            if not self.ai_anonymize_inputs:
                raise ValueError(
                    "El procesamiento en la nube requiere "
                    "anonimización de las entradas."
                )

        if self.rag_enabled:
            if not self.ai_enabled:
                raise ValueError(
                    "RAG requiere AI_ENABLED=true."
                )

            if not self.ai_local_enabled:
                raise ValueError(
                    "La recuperación documental requiere "
                    "el proveedor local de embeddings."
                )

        if self.rag_chunk_overlap >= self.rag_chunk_size:
            raise ValueError(
                "RAG_CHUNK_OVERLAP debe ser menor "
                "que RAG_CHUNK_SIZE."
            )

        if self.ai_track_costs and not self.ai_track_usage:
            raise ValueError(
                "El seguimiento de costos requiere "
                "el seguimiento de consumo."
            )

        if self.ollama_chat_model == self.ollama_embedding_model:
            raise ValueError(
                "El modelo generativo y el modelo de "
                "embeddings deben ser diferentes."
            )

        if (
            self.ai_retry_initial_delay_ms
            > self.ai_retry_max_delay_ms
        ):
            raise ValueError(
                "AI_RETRY_INITIAL_DELAY_MS no puede superar "
                "AI_RETRY_MAX_DELAY_MS."
            )

        if (
            self.ai_queue_timeout_ms
            > self.ai_execution_timeout_ms
        ):
            raise ValueError(
                "AI_QUEUE_TIMEOUT_MS no puede superar "
                "AI_EXECUTION_TIMEOUT_MS."
            )

        return self

    def validate_ollama_configuration(
        self,
    ) -> "AISettings":
        if (
            self.ollama_max_keepalive_connections
            > self.ollama_max_connections
        ):
            raise ValueError(
                "OLLAMA_MAX_KEEPALIVE_CONNECTIONS "
                "no puede superar OLLAMA_MAX_CONNECTIONS."
            )

        if (
            self.ollama_max_concurrent_requests
            > self.ollama_max_connections
        ):
            raise ValueError(
                "OLLAMA_MAX_CONCURRENT_REQUESTS "
                "no puede superar OLLAMA_MAX_CONNECTIONS."
            )

        if (
            self.ollama_max_input_tokens
            >= self.ollama_num_ctx
        ):
            raise ValueError(
                "OLLAMA_MAX_INPUT_TOKENS debe ser menor "
                "que OLLAMA_NUM_CTX."
            )

        if (
            self.ollama_health_timeout_ms
            > self.ollama_read_timeout_ms
        ):
            raise ValueError(
                "OLLAMA_HEALTH_TIMEOUT_MS no puede superar "
                "OLLAMA_READ_TIMEOUT_MS."
            )

        if (
            self.rag_enabled
            and not self.ollama_require_embedding_model
        ):
            raise ValueError(
                "RAG requiere el modelo de embeddings."
            )

        if (
            self.rag_enabled
            and not self.ollama_verify_models
        ):
            raise ValueError(
                "RAG requiere la verificación de modelos."
            )

        return self

    @property
    def has_gemini_credentials(self) -> bool:
        if self.gemini_api_key is None:
            return False

        return bool(
            self.gemini_api_key.get_secret_value().strip()
        )

    @property
    def cloud_available(self) -> bool:
        return (
            self.ai_enabled
            and self.ai_cloud_enabled
            and self.has_gemini_credentials
        )

    @property
    def local_available(self) -> bool:
        return (
            self.ai_enabled
            and self.ai_local_enabled
        )

    @property
    def ollama_configured(self) -> bool:
        return bool(
            self.ollama_url
            and self.ollama_chat_model
            and self.ollama_embedding_model
        )

    @property
    def ollama_enabled(self) -> bool:
        return (
            self.local_available
            and self.ollama_configured
        )

    @property
    def ollama_required_models(
        self,
    ) -> tuple[str, ...]:
        models: list[str] = []

        if self.ollama_require_chat_model:
            models.append(
                self.ollama_chat_model
            )

        if self.ollama_require_embedding_model:
            models.append(
                self.ollama_embedding_model
            )

        return tuple(
            dict.fromkeys(models)
        )
