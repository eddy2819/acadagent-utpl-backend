"""Environment settings for artificial intelligence services."""

from typing import Annotated, Literal

from pydantic import (
    Field,
    SecretStr,
    StringConstraints,
    model_validator,
)
from pydantic_settings import BaseSettings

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
    # Ollama
    # ------------------------------------------------------

    ollama_url: str

    ollama_chat_model: ModelName

    ollama_embedding_model: ModelName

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
