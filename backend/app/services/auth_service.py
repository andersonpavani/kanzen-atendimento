"""Serviços de autenticação: login, rotação de refresh token e logout."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError, UnprocessableError
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User

SESSION_ERROR = "Sessão inválida ou expirada."

# Hash descartável usado quando o e-mail não existe: mantém o custo do Argon2id
# semelhante ao de uma senha errada e reduz a inferência de contas por tempo.
_DUMMY_PASSWORD_HASH = hash_password("kanzen-dummy-password-not-used")


def authenticate_user(db: Session, email: str, password: str) -> User:
    """Valida credenciais. Lança `UnauthorizedError` em qualquer falha."""
    normalized_email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None:
        verify_password(password, _DUMMY_PASSWORD_HASH)
        raise UnauthorizedError("Credenciais inválidas.")
    if not verify_password(password, user.password_hash):
        raise UnauthorizedError("Credenciais inválidas.")
    if not user.is_active:
        raise UnauthorizedError("Usuário inativo.")
    return user


def revoke_user_sessions(db: Session, user_id: UUID) -> int:
    """Revoga todos os refresh tokens de um usuário (sem commit).

    Usado em desativação e troca de senha para encerrar sessões existentes.
    """
    result = db.execute(
        delete(RefreshToken).where(
            RefreshToken.user_id == user_id,
            RefreshToken.revoked_at.is_(None),
        )
    )
    return int(result.rowcount or 0)


def _issue_refresh_token(db: Session, user: User) -> str:
    """Cria uma linha de refresh token (hash) e devolve o token bruto."""
    settings = get_settings()
    raw_token = generate_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_refresh_token(raw_token),
            expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days),
        )
    )
    return raw_token


def login(db: Session, email: str, password: str) -> tuple[str, str, User]:
    """Autentica e cria uma sessão. Retorna (access_token, refresh_token, user)."""
    user = authenticate_user(db, email, password)
    access_token = create_access_token(subject=user.id, role=user.role.value)
    refresh_token = _issue_refresh_token(db, user)
    db.commit()
    return access_token, refresh_token, user


def _find_refresh_token(db: Session, raw_token: str) -> RefreshToken | None:
    """Busca o token travando a linha (serializa refreshes concorrentes)."""
    return db.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(raw_token))
        .with_for_update()
    )


def refresh_session(db: Session, raw_token: str | None) -> tuple[str, str, User]:
    """Valida o refresh token, aplica rotação e emite novos tokens.

    - Token desconhecido/expirado/revogado → 401.
    - Reuso de token já rotacionado → revoga todas as sessões do usuário (detecção de roubo).
    """
    if not raw_token:
        raise UnauthorizedError(SESSION_ERROR)

    token_row = _find_refresh_token(db, raw_token)
    now = datetime.now(UTC)

    if token_row is None:
        raise UnauthorizedError(SESSION_ERROR)

    if token_row.revoked_at is not None:
        # Rotação já utilizada: possível replay. Revoga todas as sessões do usuário.
        db.execute(delete(RefreshToken).where(RefreshToken.user_id == token_row.user_id))
        db.commit()
        raise UnauthorizedError(SESSION_ERROR)

    if token_row.expires_at <= now:
        token_row.revoked_at = now
        db.commit()
        raise UnauthorizedError(SESSION_ERROR)

    user = db.get(User, token_row.user_id)
    if user is None or not user.is_active:
        token_row.revoked_at = now
        db.commit()
        raise UnauthorizedError(SESSION_ERROR)

    # Rotação: revoga o token atual e emite um novo.
    token_row.revoked_at = now
    access_token = create_access_token(subject=user.id, role=user.role.value)
    refresh_token = _issue_refresh_token(db, user)
    db.commit()
    return access_token, refresh_token, user


def logout(db: Session, raw_token: str | None) -> None:
    """Revoga o refresh token informado (operação idempotente)."""
    if not raw_token:
        return
    token_row = _find_refresh_token(db, raw_token)
    if token_row is not None and token_row.revoked_at is None:
        token_row.revoked_at = datetime.now(UTC)
        db.commit()


def change_password(
    db: Session,
    user: User,
    *,
    current_password: str,
    new_password: str,
) -> None:
    """Troca a senha do próprio usuário e encerra todas as sessões.

    Exige a senha atual (mesmo com sessão válida) e revoga os refresh tokens de
    todos os dispositivos. O frontend encerra a sessão local e pede novo login.
    """
    if not verify_password(current_password, user.password_hash):
        raise UnprocessableError("Senha atual incorreta.")
    if verify_password(new_password, user.password_hash):
        raise UnprocessableError("A nova senha deve ser diferente da senha atual.")
    user.password_hash = hash_password(new_password)
    revoke_user_sessions(db, user.id)
    db.commit()
