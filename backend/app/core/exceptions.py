"""Exceções de domínio e handlers HTTP padronizados.

Todos os erros de aplicação são respondidos no formato `{"detail": "..."}`,
compatível com o formato padrão do FastAPI (`HTTPException`).
"""

import logging

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger("kanzen.errors")


class AppError(Exception):
    """Erro base da aplicação."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_message: str = "Erro interno."

    def __init__(self, message: str | None = None, extra: dict | None = None) -> None:
        self.message = message or self.default_message
        self.extra = extra or {}
        super().__init__(self.message)


class UnauthorizedError(AppError):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_message = "Não autenticado."


class ForbiddenError(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    default_message = "Acesso negado."


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    default_message = "Registro não encontrado."


class ConflictError(AppError):
    status_code = status.HTTP_409_CONFLICT
    default_message = "Conflito com o estado atual do recurso."


class UnprocessableError(AppError):
    """Dados recebidos válidos sintaticamente, porém inválidos pelo negócio."""

    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    default_message = "Dados inválidos."


class PayloadTooLargeError(AppError):
    """Arquivo/requisição acima do limite configurado."""

    status_code = status.HTTP_413_CONTENT_TOO_LARGE
    default_message = "Arquivo acima do tamanho máximo permitido."


class UnsupportedMediaTypeError(AppError):
    """Extensão, MIME ou conteúdo do arquivo não autorizado."""

    status_code = status.HTTP_415_UNSUPPORTED_MEDIA_TYPE
    default_message = "Tipo de arquivo não permitido."


class ServiceUnavailableError(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_message = "Serviço indisponível."


class TooManyRequestsError(AppError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_message = "Muitas tentativas. Tente novamente em instantes."


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def register_exception_handlers(app: FastAPI) -> None:
    """Registra os handlers de erro padronizados."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        headers: dict[str, str] = {}
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            headers["WWW-Authenticate"] = "Bearer"
        if exc.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            retry_after = exc.extra.get("retry_after")
            if retry_after is not None:
                headers["Retry-After"] = str(max(1, int(retry_after)))
        payload = {"detail": exc.message, **exc.extra}
        return JSONResponse(payload, status_code=exc.status_code, headers=headers)

    @app.exception_handler(SQLAlchemyError)
    async def handle_db_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        # Não vazar detalhes internos do banco (SQL/parâmetros podem conter conteúdo
        # de descrições e comentários). Apenas o tipo do erro é registrado.
        logger.error(
            "Erro de banco de dados em %s %s (tipo=%s)",
            request.method,
            request.url.path,
            type(exc).__name__,
            extra={"request_id": _request_id(request)},
        )
        return JSONResponse(
            {"detail": "Erro ao acessar o banco de dados."},
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "Erro inesperado em %s %s",
            request.method,
            request.url.path,
            extra={"request_id": _request_id(request)},
        )
        return JSONResponse(
            {"detail": "Erro interno do servidor."},
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
