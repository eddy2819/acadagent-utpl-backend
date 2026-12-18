from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.v1.router import router
from src.config import get_settings
from src.core.constants import API_V1_PREFIX
from src.core.exception_handlers import ErrorResponse, register_error_handlers
from src.core.logging import configure_logging

settings = get_settings()
configure_logging(settings.log_level)

app = FastAPI(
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
