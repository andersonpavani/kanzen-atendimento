"""Middlewares de requisição: identificador, log estruturado, limites e headers.

O `X-Request-ID` é aceito do cliente apenas quando tem formato seguro; caso
contrário, é gerado. O mesmo identificador aparece nos logs e na resposta.
"""

from __future__ import annotations

import logging
import re
import time
import uuid

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("kanzen.access")

_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
_SECURITY_HEADERS = (
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"no-referrer"),
    (b"permissions-policy", b"geolocation=(), microphone=(), camera=()"),
)
_HEALTH_PATHS = ("/api/v1/health", "/api/v1/health/live", "/api/v1/health/ready")
_MAX_CONTENT_LENGTH_TEST = 1 << 62


def _request_id_from(headers: Headers) -> str:
    supplied = headers.get("x-request-id", "").strip()
    if supplied and _REQUEST_ID_RE.fullmatch(supplied):
        return supplied
    return uuid.uuid4().hex


def _append_header(message: Message, name: bytes, value: bytes) -> None:
    headers = MutableHeaders(scope=message)  # type: ignore[arg-type]
    header_name = name.decode("latin-1").lower()
    if header_name not in {key.lower() for key in headers}:
        headers.append(header_name, value.decode("latin-1"))


class RequestContextMiddleware:
    """Adiciona request ID, headers de segurança, limite de corpo e log de acesso."""

    def __init__(self, app: ASGIApp, *, max_body_bytes: int) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            # WebSocket e lifespan não recebem headers HTTP nem log de acesso.
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        request_id = _request_id_from(headers)
        scope.setdefault("state", {})
        scope["state"]["request_id"] = request_id

        started = time.perf_counter()
        status_code = 500

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                _append_header(message, b"x-request-id", request_id.encode("ascii"))
                for name, value in _SECURITY_HEADERS:
                    _append_header(message, name, value)
                path = str(scope.get("path", ""))
                if path.startswith("/api/"):
                    # Respostas autenticadas não devem ser cacheadas pelo navegador
                    # nem por proxies intermediários.
                    _append_header(message, b"cache-control", b"no-store")
            await send(message)

        try:
            content_length = headers.get("content-length")
            if content_length is not None:
                try:
                    declared = int(content_length)
                except ValueError:
                    declared = _MAX_CONTENT_LENGTH_TEST
                if declared > self.max_body_bytes:
                    response = JSONResponse(
                        {"detail": "Requisição acima do tamanho máximo permitido."},
                        status_code=413,
                    )
                    await response(scope, receive, send_wrapper)
                    return
            await self.app(scope, receive, send_wrapper)
        finally:
            path = str(scope.get("path", ""))
            if path not in _HEALTH_PATHS:
                elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
                logger.info(
                    "http_request",
                    extra={
                        "request_id": request_id,
                        "method": scope.get("method"),
                        "path": path,
                        "status_code": status_code,
                        "duration_ms": elapsed_ms,
                        "client_ip": (scope.get("client") or ("unknown", 0))[0],
                    },
                )


__all__ = ["RequestContextMiddleware"]
