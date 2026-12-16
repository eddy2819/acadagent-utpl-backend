import logging
from http import HTTPStatus
from time import perf_counter
from traceback import extract_tb
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from src.core.constants import REQUEST_ID_HEADER
from src.core.exceptions import AppError
from src.core.logging import request_id

logger = logging.getLogger(__name__)


class FieldError(BaseModel):
    loc: list[str | int]
    type: str


class ErrorResponse(BaseModel):
    code: str
    detail: str
    request_id: str
    errors: list[FieldError]


def error_response(
    request: Request,
    status: int,
    code: str,
    detail: str,
    *,
    headers: dict[str, str] | None = None,
    errors: list[FieldError] | None = None,
) -> JSONResponse:
    request.state.error_code = code
    if status == 401 and not headers:
        headers = {"WWW-Authenticate": "Bearer"}
    body = ErrorResponse(
        code=code,
        detail=detail,
        request_id=request.state.request_id,
        errors=errors or [],
    )
    return JSONResponse(body.model_dump(), status_code=status, headers=headers)


async def handle_application(request: Request, exc: AppError) -> JSONResponse:
    return error_response(request, exc.status_code, exc.code, exc.detail)


async def handle_validation(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    # El valor original, el contexto y el mensaje pueden incluir datos del usuario.
    errors = [FieldError(loc=list(e["loc"]), type=e["type"]) for e in exc.errors()]
    return error_response(
        request, 422, "validation_error", "Revisa los campos indicados.", errors=errors
    )


async def handle_http(request: Request, exc: HTTPException) -> JSONResponse:
    status = exc.status_code
    messages = {
        400: "Solicitud inválida.",
        401: "Se requiere autenticación.",
        403: "Acceso denegado.",
        404: "Recurso no encontrado.",
        405: "Método no permitido.",
    }
    try:
        fallback = HTTPStatus(status).phrase
    except ValueError:
        fallback = "Error HTTP"
    return error_response(
        request,
        status,
        f"http_{status}",
        messages.get(status, fallback),
        headers=dict(exc.headers or {}),
    )


class RequestLogMiddleware:
    """Correlación por solicitud, también para errores sin respuesta iniciada."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope)
        identifier = str(uuid4())
        request.state.request_id = identifier
        token = request_id.set(identifier)
        started = perf_counter()
        status: int | None = None
        extra = {}

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = identifier
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        except Exception as exc:
            # Nunca serializar mensajes internos, trazas con valores ni el cuerpo.
            extra["exception_type"] = type(exc).__name__
            frames = extract_tb(exc.__traceback__, limit=-1)
            if frames:
                extra["location"] = f"{frames[0].name}:{frames[0].lineno}"
            if status is not None:
                # Una respuesta iniciada no puede reemplazarse por otro JSON.
                raise
            response = await handle_application(request, AppError())
            await response(scope, receive, send_with_id)
        finally:
            try:
                level = logging.ERROR if extra or (status or 0) >= 500 else logging.INFO
                logger.log(
                    level,
                    "http_request",
                    extra={
                        **extra,
                        "method": request.method,
                        "route": getattr(scope.get("route"), "path", None),
                        "status_code": status,
                        "duration_ms": round((perf_counter() - started) * 1000, 2),
                        "error_code": getattr(request.state, "error_code", None),
                    },
                )
            finally:
                request_id.reset(token)


def register_error_handlers(app: FastAPI) -> None:
    app.add_middleware(RequestLogMiddleware)
    app.exception_handler(AppError)(handle_application)
    app.exception_handler(RequestValidationError)(handle_validation)
    app.exception_handler(HTTPException)(handle_http)
