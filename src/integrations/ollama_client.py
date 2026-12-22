"""Asynchronous HTTP client for the local Ollama server."""

import asyncio
from collections.abc import Mapping
from typing import Any, Self

import httpx

from src.ai.configuration.settings import AISettings
from src.ai.exceptions import (
    AIClientClosedError,
    AIProviderDisabledError,
    OllamaConnectionError,
    OllamaInvalidRequestError,
    OllamaInvalidResponseError,
    OllamaTimeoutError,
)
from src.ai.observability.ollama import OllamaMetrics
from src.ai.providers.ollama.errors import raise_for_ollama_status
from src.schemas.ai_ollama_generation import (
    OllamaChatRequest,
)


class OllamaClient:
    """Manage communication with a configured Ollama instance."""

    def __init__(
        self,
        settings: AISettings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self._settings = settings
        self.metrics = OllamaMetrics(settings.ai_track_usage)

        self._transport = transport

        self._client: httpx.AsyncClient | None = None

        self._closed = False

        self._lock = asyncio.Lock()

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def initialized(self) -> bool:
        return (
            self._client is not None
            and not self._client.is_closed
        )

    def _ensure_enabled(self) -> None:
        if self._closed:
            raise AIClientClosedError(
                "El cliente Ollama estÃ¡ cerrado."
            )

        if not self._settings.ollama_enabled:
            raise AIProviderDisabledError(
                "El procesamiento local con Ollama "
                "estÃ¡ deshabilitado."
            )

    def _build_timeout(
        self,
        timeout_ms: int | None = None,
    ) -> httpx.Timeout:
        settings = self._settings

        read_timeout = (
            timeout_ms
            if timeout_ms is not None
            else settings.ollama_read_timeout_ms
        )

        return httpx.Timeout(
            connect=(
                settings.ollama_connect_timeout_ms
                / 1000
            ),
            read=read_timeout / 1000,
            write=(
                settings.ollama_write_timeout_ms
                / 1000
            ),
            pool=(
                settings.ollama_pool_timeout_ms
                / 1000
            ),
        )

    def _build_limits(self) -> httpx.Limits:
        settings = self._settings

        return httpx.Limits(
            max_connections=(
                settings.ollama_max_connections
            ),
            max_keepalive_connections=(
                settings.ollama_max_keepalive_connections
            ),
            keepalive_expiry=(
                settings.ollama_keepalive_expiry_seconds
            ),
        )

    async def _get_client(
        self,
    ) -> httpx.AsyncClient:
        self._ensure_enabled()

        if self._client is not None:
            return self._client

        async with self._lock:
            self._ensure_enabled()

            if self._client is None:
                self._client = httpx.AsyncClient(
                    base_url=self._settings.ollama_url,
                    timeout=self._build_timeout(),
                    limits=self._build_limits(),
                    transport=self._transport,
                    follow_redirects=False,
                    trust_env=False,
                    headers={
                        "Accept": "application/json",
                        "Content-Type": "application/json",
                    },
                )

            return self._client

    async def _request_json(
        self,
        method: str,
        path: str,
        *,
        payload: Mapping[str, Any] | None = None,
        timeout_ms: int | None = None,
        model_request: bool = False,
    ) -> dict[str, Any]:
        client = await self._get_client()

        deadline_ms = (
            timeout_ms
            if timeout_ms is not None
            else self._settings.ollama_read_timeout_ms
        )

        try:
            async with asyncio.timeout(
                deadline_ms / 1000
            ):
                response = await client.request(
                    method=method,
                    url=path,
                    json=(
                        dict(payload)
                        if payload is not None
                        else None
                    ),
                    timeout=self._build_timeout(
                        timeout_ms
                    ),
                )

        except (
            TimeoutError,
            httpx.TimeoutException,
        ):
            raise OllamaTimeoutError(
                "La solicitud a Ollama excediÃ³ "
                "el tiempo permitido."
            ) from None

        except httpx.ConnectError:
            raise OllamaConnectionError(
                "No se pudo establecer conexiÃ³n "
                "con el servidor Ollama."
            ) from None

        except httpx.RequestError:
            raise OllamaInvalidResponseError(
                "OcurriÃ³ un error de comunicaciÃ³n "
                "con el servidor Ollama."
            ) from None

        raise_for_ollama_status(
            response,
            model_request=model_request,
        )

        try:
            result = response.json()

        except (ValueError, RecursionError):
            raise OllamaInvalidResponseError(
                "Ollama devolviÃ³ una respuesta JSON invÃ¡lida."
            ) from None

        if not isinstance(result, dict):
            raise OllamaInvalidResponseError(
                "Ollama devolviÃ³ una estructura inesperada."
            )

        if result.get("error"):
            raise OllamaInvalidResponseError(
                "Ollama informÃ³ un error durante "
                "el procesamiento."
            )

        return result

    async def version(
        self,
    ) -> dict[str, Any]:
        return await self._request_json(
            "GET",
            "/api/version",
            timeout_ms=(
                self._settings.ollama_health_timeout_ms
            ),
        )

    async def list_models(
        self,
    ) -> dict[str, Any]:
        return await self._request_json(
            "GET",
            "/api/tags",
            timeout_ms=(
                self._settings.ollama_health_timeout_ms
            ),
        )

    async def show_model(
        self,
        model: str,
    ) -> dict[str, Any]:
        return await self._request_json(
            "POST",
            "/api/show",
            payload={
                "model": model,
                "verbose": False,
            },
            timeout_ms=(
                self._settings.ollama_health_timeout_ms
            ),
            model_request=True,
        )

    async def running_models(
        self,
    ) -> dict[str, Any]:
        return await self._request_json(
            "GET",
            "/api/ps",
            timeout_ms=(
                self._settings.ollama_health_timeout_ms
            ),
        )

    async def embed(
        self, texts: tuple[str, ...], *, timeout_ms: int
    ) -> dict[str, Any]:
        """Preserve input order and reject truncation of academic fragments."""
        self._ensure_enabled()
        if not 1 <= len(texts) <= self._settings.ai_embedding_batch_size or any(
            not text.strip() for text in texts
        ):
            raise OllamaInvalidRequestError("Lote de embeddings inválido.")
        with self.metrics.measure("embed") as capture:
            response = await self._request_json(
                "POST",
                "/api/embed",
                payload={
                    "model": self._settings.ollama_embedding_model,
                    "input": list(texts),
                    "truncate": False,
                    "keep_alive": self._settings.ollama_keep_alive,
                },
                timeout_ms=min(timeout_ms, self._settings.ai_embedding_timeout_ms,
                               self._settings.ollama_read_timeout_ms),
                model_request=True,
            )
            capture(response)
            return response

    async def chat(
        self,
        request: OllamaChatRequest,
        *,
        timeout_ms: int | None = None,
    ) -> dict[str, Any]:
        self._ensure_enabled()

        if request.model != self._settings.ollama_chat_model:
            raise OllamaInvalidRequestError(
                "El modelo solicitado no estÃ¡ autorizado "
                "para generaciÃ³n documental."
            )

        if request.stream:
            raise OllamaInvalidRequestError(
                "La generaciÃ³n documental requiere "
                "una respuesta completa."
            )

        effective_timeout = min(
            (
                timeout_ms
                if timeout_ms is not None
                else self._settings.ai_document_timeout_ms
            ),
            self._settings.ollama_read_timeout_ms,
        )

        if effective_timeout <= 0:
            raise OllamaInvalidRequestError(
                "El tiempo de espera debe ser positivo."
            )

        payload = request.model_dump(
            mode="json"
        )

        if request.format is None:
            payload.pop(
                "format",
                None,
            )

        with self.metrics.measure("chat") as capture:
            response = await self._request_json(
                "POST",
                "/api/chat",
                payload=payload,
                timeout_ms=effective_timeout,
                model_request=True,
            )
            capture(response)
            return response

    async def aclose(self) -> None:
        async with self._lock:
            if self._closed:
                return

            self._closed = True

            client = self._client

            self._client = None

        if client is not None:
            await client.aclose()

    async def __aenter__(self) -> Self:
        self._ensure_enabled()

        return self

    async def __aexit__(
        self,
        exc_type: object,
        exc_value: object,
        traceback: object,
    ) -> None:
        await self.aclose()
