from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.ai.configuration.runtime import (
    get_ai_runtime,
)
from src.ai.execution.concurrency import (
    AIConcurrencyController,
)
from src.ai.providers.factory import (
    GenerativeProviderFactory,
)
from src.ai.providers.gemini.provider import (
    GeminiProvider,
)
from src.ai.providers.ollama.embedding_provider import OllamaEmbeddingProvider
from src.ai.providers.ollama.provider import OllamaProvider
from src.api.v1.router import router
from src.config import get_settings
from src.core.constants import API_V1_PREFIX
from src.core.exception_handlers import (
    ErrorResponse,
    register_error_handlers,
)
from src.core.logging import configure_logging
from src.integrations.gemini_client import (
    GeminiClient,
)
from src.integrations.ollama_client import OllamaClient

settings = get_settings()

ai_runtime = get_ai_runtime()

configure_logging(settings.log_level)


@asynccontextmanager
async def lifespan(
    application: FastAPI,
) -> AsyncIterator[None]:
    concurrency = AIConcurrencyController(
        max_concurrent_requests=(
            settings.ai_max_concurrent_requests
        ),

        queue_timeout_ms=(
            settings.ai_queue_timeout_ms
        ),
    )

    gemini_client = GeminiClient(
        settings
    )

    gemini_provider = GeminiProvider(
        client=gemini_client,
        settings=settings,
        concurrency=concurrency,
    )

    provider_factory = GenerativeProviderFactory()

    provider_factory.register(
        gemini_provider
    )

    ollama_concurrency = AIConcurrencyController(
        max_concurrent_requests=settings.ollama_max_concurrent_requests,
        queue_timeout_ms=settings.ai_queue_timeout_ms,
    )
    ollama_client = OllamaClient(settings)
    provider_factory.register(
        OllamaProvider(
            client=ollama_client,
            settings=settings,
            concurrency=ollama_concurrency,
        )
    )
    application.state.embedding_provider = OllamaEmbeddingProvider(
        client=ollama_client,
        settings=settings,
        concurrency=ollama_concurrency,
    )
    application.state.ollama_client = ollama_client
    application.state.ollama_concurrency = ollama_concurrency
    application.state.ai_runtime = ai_runtime

    application.state.ai_concurrency = concurrency

    application.state.gemini_client = gemini_client

    application.state.ai_providers = provider_factory

    try:
        yield

    finally:
        await provider_factory.aclose()


app = FastAPI(
    lifespan=lifespan,

    title=settings.app_name,

    description=(
        "Backend del sistema de homologación "
        "y validación de propuestas TIC."
    ),

    version=settings.app_version,

    debug=settings.app_debug,
)


register_error_handlers(app)


app.add_middleware(
    CORSMiddleware,

    allow_origins=settings.cors_allowed_origins,

    allow_credentials=False,

    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "OPTIONS",
    ],

    allow_headers=[
        "Authorization",
        "Content-Type",
    ],

    expose_headers=[
        "Content-Disposition",
        "X-Request-ID",
    ],
)


app.include_router(
    router,

    prefix=API_V1_PREFIX,

    responses={
        422: {
            "model": ErrorResponse,
            "description": "Datos inválidos.",
        },

        500: {
            "model": ErrorResponse,
            "description": "Error interno.",
        },

        "default": {
            "model": ErrorResponse,
            "description": "Error de la solicitud.",
        },
    },
)
