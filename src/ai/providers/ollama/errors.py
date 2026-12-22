"""Translate Ollama HTTP failures without forwarding document content."""

from math import isfinite

import httpx

from src.ai.exceptions import (
    AIProviderAuthenticationError,
    OllamaContextError,
    OllamaInvalidRequestError,
    OllamaMemoryError,
    OllamaModelNotInstalledError,
    OllamaQueueFullError,
    OllamaTimeoutError,
    OllamaUnavailableError,
)


def _retry_after(response: httpx.Response) -> float | None:
    try:
        seconds = float(response.headers["retry-after"])
    except (KeyError, ValueError):
        return None
    return seconds if isfinite(seconds) and seconds >= 0 else None


def raise_for_ollama_status(response: httpx.Response, *, model_request: bool) -> None:
    if response.is_success:
        return

    status = response.status_code
    if status in (401, 403):
        raise AIProviderAuthenticationError(
            "Acceso a Ollama denegado.", status_code=status
        )
    if status == 404 and model_request:
        raise OllamaModelNotInstalledError(
            "Modelo local no instalado.", status_code=status
        )
    if status in (408, 504):
        raise OllamaTimeoutError(
            "Tiempo de espera agotado en Ollama.", status_code=status
        )

    # Some runner failures share HTTP 500. Never persist the original message.
    detail = response.text[:2048].casefold()
    if status == 413 or any(
        term in detail
        for term in (
            "context length",
            "context window",
            "input too long",
            "prompt too long",
        )
    ):
        raise OllamaContextError(
            "La entrada excede el contexto local.", status_code=status
        )
    if any(
        term in detail
        for term in (
            "out of memory",
            "requires more system memory",
            "insufficient memory",
            "unable to allocate",
            "failed to allocate",
        )
    ):
        raise OllamaMemoryError(
            "Memoria insuficiente para el modelo local.", status_code=status
        )
    if status == 429 or (status == 503 and ("queue" in detail or "busy" in detail)):
        raise OllamaQueueFullError(
            "La cola de Ollama está llena.",
            status_code=status,
            retry_after_seconds=_retry_after(response),
        )
    if status >= 500:
        error = OllamaUnavailableError(
            "Fallo del servidor Ollama.",
            status_code=status,
            retry_after_seconds=_retry_after(response),
        )
        error.retryable = status in (500, 502, 503)
        raise error
    raise OllamaInvalidRequestError(
        "Solicitud rechazada por Ollama.", status_code=status
    )
