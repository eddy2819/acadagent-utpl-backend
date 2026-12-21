from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.ai.configuration.runtime import get_ai_runtime
from src.api.v1.router import router
from src.config import get_settings
from src.core.constants import API_V1_PREFIX
from src.core.exception_handlers import ErrorResponse, register_error_handlers
from src.core.logging import configure_logging
from src.integrations.gemini_client import GeminiClient

settings = get_settings()
ai_runtime = get_ai_runtime()
configure_logging(settings.log_level)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    client = GeminiClient(settings)
    application.state.gemini_client = client
    try:
        yield
    finally:
        await client.aclose()


app = FastAPI(
    lifespan=lifespan,
    title=settings.app_name,
    description="Backend del sistema de homologación y validación de propuestas TIC.",
    version=settings.app_version,
    debug=settings.app_debug,
)

register_error_handlers(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["Content-Disposition", "X-Request-ID"],
)
app.include_router(
    router,
    prefix=API_V1_PREFIX,
    responses={
        422: {"model": ErrorResponse, "description": "Datos inválidos."},
        500: {"model": ErrorResponse, "description": "Error interno."},
        "default": {"model": ErrorResponse, "description": "Error de la solicitud."},
    },
)
