"""Translate Gemini SDK errors into safe application exceptions."""

import math

from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import httpx

from src.ai.exceptions import (
    AIProviderAuthenticationError,
    AIProviderConnectionError,
    AIProviderError,
    AIProviderInvalidRequestError,
    AIProviderModelError,
    AIProviderRateLimitError,
    AIProviderTimeoutError,
    AIProviderUnavailableError,
)


def extract_status_code(
    error: Exception,
) -> int | None:
    for attribute in (
        "status_code",
        "code",
    ):
        value = getattr(
            error,
            attribute,
            None,
        )

        if isinstance(value, int) and 100 <= value <= 599:
            return value

    response = getattr(
        error,
        "response",
        None,
    )

    value = getattr(
        response,
        "status_code",
        None,
    )

    if isinstance(value, int):
        return value

    return None


def extract_retry_after(
    error: Exception,
) -> float | None:
    response = getattr(
        error,
        "response",
        None,
    )

    headers = getattr(
        response,
        "headers",
        None,
    )

    if not headers:
        return None

    value = headers.get("Retry-After")

    if not value:
        return None

    try:
        seconds = float(value)

        if math.isfinite(seconds):
            return max(0.0, seconds)

        return None

    except (TypeError, ValueError):
        pass

    try:
        retry_date = parsedate_to_datetime(
            value
        )

        if retry_date.tzinfo is None:
            retry_date = retry_date.replace(
                tzinfo=UTC
            )

        remaining = (
            retry_date - datetime.now(UTC)
        ).total_seconds()

        return max(0.0, remaining)

    except (TypeError, ValueError, OverflowError):
        return None


def translate_gemini_error(
    error: Exception,
) -> AIProviderError:
    status = extract_status_code(error)

    error_name = type(error).__name__

    if status in {401, 403}:
        return AIProviderAuthenticationError(
            "Gemini rechazó las credenciales o permisos.",
            status_code=status,
        )

    if status == 404:
        return AIProviderModelError(
            "El modelo solicitado no está disponible.",
            status_code=status,
        )

    if status == 429:
        return AIProviderRateLimitError(
            "Gemini alcanzó el límite de solicitudes o cuota.",
            status_code=status,
            retry_after_seconds=extract_retry_after(error),
        )

    if (
        isinstance(
            error,
            (TimeoutError, httpx.TimeoutException),
        )
        or error_name == "APITimeoutError"
        or status in {408, 504}
    ):
        return AIProviderTimeoutError(
            "Gemini excedió el tiempo permitido.",
            status_code=status,
            retry_after_seconds=extract_retry_after(error),
        )

    if status in {500, 502, 503}:
        return AIProviderUnavailableError(
            "Gemini no está disponible temporalmente.",
            status_code=status,
            retry_after_seconds=extract_retry_after(error),
        )

    if status in {400, 405, 409, 413, 422}:
        return AIProviderInvalidRequestError(
            "Gemini rechazó los parámetros de la solicitud.",
            status_code=status,
        )

    if (
        isinstance(error, httpx.TransportError)
        or error_name == "APIConnectionError"
    ):
        return AIProviderConnectionError(
            "No se pudo completar la conexión con Gemini.",
            status_code=status,
            retry_after_seconds=extract_retry_after(error),
        )

    return AIProviderError(
        "Ocurrió un error durante la comunicación con Gemini.",
        status_code=status,
    )
