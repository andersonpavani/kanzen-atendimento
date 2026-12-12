"""Endpoints de autenticação: login, refresh, logout e usuário atual."""

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import enforce_csrf_origin, get_current_user
from app.core.exceptions import TooManyRequestsError, UnauthorizedError
from app.core.rate_limit import (
    login_account_limiter,
    login_ip_limiter,
    login_keys,
)
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, PasswordChangeRequest, TokenResponse
from app.schemas.user import UserRead
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_refresh_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=token,
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite="strict",
        path=settings.refresh_cookie_path,
    )


def _clear_refresh_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path=settings.refresh_cookie_path,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite="strict",
    )


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    """Autentica por e-mail e senha e inicia uma sessão (refresh token em cookie HttpOnly)."""
    account_key, ip_key = login_keys(request, payload.email)
    for limiter, key in (
        (login_account_limiter, account_key),
        (login_ip_limiter, ip_key),
    ):
        retry_after = limiter.retry_after(key)
        if retry_after is not None:
            raise TooManyRequestsError(
                "Muitas tentativas de login. Aguarde antes de tentar novamente.",
                extra={"retry_after": retry_after},
            )

    try:
        access_token, refresh_token, user = auth_service.login(db, payload.email, payload.password)
    except UnauthorizedError:
        login_account_limiter.record_failure(account_key)
        login_ip_limiter.record_failure(ip_key)
        raise
    else:
        login_account_limiter.reset(account_key)

    _set_refresh_cookie(response, refresh_token, settings)
    return TokenResponse(access_token=access_token, user=UserRead.model_validate(user))


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    """Renova a sessão: valida o refresh token (cookie) e aplica rotação."""
    enforce_csrf_origin(request)
    raw_token = request.cookies.get(settings.refresh_cookie_name)
    access_token, refresh_token, user = auth_service.refresh_session(db, raw_token)
    _set_refresh_cookie(response, refresh_token, settings)
    return TokenResponse(access_token=access_token, user=UserRead.model_validate(user))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Revoga o refresh token da sessão e limpa o cookie (idempotente)."""
    enforce_csrf_origin(request)
    raw_token = request.cookies.get(settings.refresh_cookie_name)
    auth_service.logout(db, raw_token)
    _clear_refresh_cookie(response, settings)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    payload: PasswordChangeRequest,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Troca a senha do próprio usuário e encerra todas as sessões."""
    auth_service.change_password(
        db,
        user,
        current_password=payload.current_password,
        new_password=payload.new_password,
    )
    _clear_refresh_cookie(response, settings)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserRead)
def me(user: User = Depends(get_current_user)) -> UserRead:
    """Retorna o usuário autenticado."""
    return UserRead.model_validate(user)
