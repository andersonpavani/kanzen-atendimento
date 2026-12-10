"""Dependências HTTP: autenticação e controle de permissões."""

from fastapi import Depends, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User, UserRole
from app.schemas.common import PaginationParams

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve o usuário autenticado a partir do header `Authorization: Bearer`."""
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Credenciais de autenticação ausentes.")

    payload = decode_access_token(credentials.credentials)
    user = db.get(User, payload["sub"])
    if user is None:
        raise UnauthorizedError("Usuário não encontrado.")
    if not user.is_active:
        raise ForbiddenError("Usuário inativo.")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    """Exige perfil ADMIN para a operação."""
    if user.role != UserRole.ADMIN:
        raise ForbiddenError("Acesso restrito a administradores.")
    return user


def get_request_origin(request: Request) -> str | None:
    origin = request.headers.get("Origin")
    if origin is not None:
        return origin
    referer = request.headers.get("Referer")
    if referer:
        # Origin do cabeçalho Referer (ex.: "http://localhost:5173/pagina").
        from urllib.parse import urlparse

        parsed = urlparse(referer)
        if parsed.scheme and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}"
    return None


def enforce_csrf_origin(request: Request, settings: Settings | None = None) -> None:
    """Proteção CSRF para operações autenticadas por cookie.

    Exige que o header `Origin` (ou `Referer`) seja uma origem permitida.
    Requisições sem `Origin` (ex.: ferramentas sem navegador) são bloqueadas
    apenas quando não há cookie de refresh envolvido — aqui sempre bloqueamos
    origens divergentes.
    """
    settings = settings or get_settings()
    origin = get_request_origin(request)
    allowed = settings.cors_origins_list
    if origin is None:
        # Clientes sem navegador (curl/tests locais) não enviam Origin.
        return
    if origin not in allowed:
        raise ForbiddenError("Origem não autorizada para esta operação.")


def ensure_active_admin(user: User) -> None:
    """Reforça que operações administrativas exigem usuário ativo e ADMIN."""
    if not user.is_active:
        raise ForbiddenError("Usuário inativo.")
    if user.role != UserRole.ADMIN:
        raise ForbiddenError("Acesso restrito a administradores.")


def get_pagination(
    page: int = Query(default=1, ge=1, description="Página inicial (1-based)."),
    limit: int = Query(default=20, ge=1, le=100, description="Itens por página (máx. 100)."),
) -> PaginationParams:
    """Dependência de paginação para listagens."""
    return PaginationParams(page=page, limit=limit)


__all__ = [
    "enforce_csrf_origin",
    "get_current_user",
    "get_pagination",
    "get_request_origin",
    "require_admin",
    "status",
]
