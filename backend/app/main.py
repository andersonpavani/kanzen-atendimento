"""Aplicação FastAPI — ponto de entrada da API."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.middleware import RequestContextMiddleware
from app.realtime.hub import notification_hub

_EXTRA_LOG_FIELDS = (
    "request_id",
    "method",
    "path",
    "status_code",
    "duration_ms",
    "client_ip",
)


def configure_logging(level: str) -> None:
    """Configura logs estruturados (JSON leve) em stdout."""
    import json
    import sys
    from datetime import UTC, datetime

    class JsonFormatter(logging.Formatter):
        def format(self, record: logging.LogRecord) -> str:
            payload: dict[str, object] = {
                "timestamp": datetime.now(UTC).isoformat(),
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
            }
            for field in _EXTRA_LOG_FIELDS:
                value = getattr(record, field, None)
                if value is not None:
                    payload[field] = value
            if record.exc_info:
                payload["exception"] = self.formatException(record.exc_info)
            return json.dumps(payload, ensure_ascii=False)

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())

    # Mantém também os logs do servidor ASGI no mesmo formato estruturado.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(name)
        logger.handlers = [handler]
        logger.propagate = False
        logger.setLevel(level.upper())


settings = get_settings()
configure_logging(settings.log_level)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Associa o hub de notificações ao event loop da aplicação."""
    loop = asyncio.get_running_loop()
    notification_hub.bind_loop(loop)
    try:
        yield
    finally:
        notification_hub.unbind_loop(loop)


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="API interna de gestão de atendimentos da Kanzen Informática.",
    docs_url="/docs" if settings.docs_enabled else None,
    redoc_url="/redoc" if settings.docs_enabled else None,
    openapi_url="/openapi.json" if settings.docs_enabled else None,
    lifespan=lifespan,
)

# CORS explícito (necessário para acesso direto à API; em dev o Vite faz proxy).
# Em produção a aplicação é servida na mesma origem pelo Nginx, então o CORS
# fica restrito às origens configuradas e aos cabeçalhos realmente usados.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "X-Request-ID", "Range"],
    expose_headers=["X-Request-ID", "Content-Range", "Content-Disposition"],
)
# Deve ser o middleware mais externo (último adicionado) para cobrir também as
# respostas de CORS e de erro com request ID e cabeçalhos de segurança.
app.add_middleware(RequestContextMiddleware, max_body_bytes=settings.max_request_body_bytes)

register_exception_handlers(app)
app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/", tags=["root"])
def root() -> dict[str, str | None]:
    """Endpoint raiz informativo (sem dados sensíveis)."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "api": settings.api_v1_prefix,
        "docs": "/docs" if settings.docs_enabled else None,
    }
