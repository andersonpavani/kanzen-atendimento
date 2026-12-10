"""Segurança: hash de senhas (Argon2id), emissão de tokens e hash de refresh token."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import (
    HashingError,
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError

# Argon2id — parâmetros recomendados (RFC 9106) via defaults do argon2-cffi.
_password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Gera o hash Argon2id de uma senha."""
    try:
        return _password_hasher.hash(password)
    except HashingError as exc:  # pragma: no cover - condição extrema
        raise UnauthorizedError("Não foi possível processar a senha.") from exc


def verify_password(password: str, password_hash: str) -> bool:
    """Verifica uma senha contra o hash armazenado."""
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def create_access_token(*, subject: UUID | str, role: str) -> str:
    """Emite um access token JWT de curta duração."""
    settings = get_settings()
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(subject),
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
        "jti": secrets.token_urlsafe(16),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decodifica e valida um access token. Lança `UnauthorizedError` se inválido."""
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Token inválido ou expirado.") from exc
    if payload.get("type") != "access" or not payload.get("sub") or "exp" not in payload:
        raise UnauthorizedError("Token inválido.")
    try:
        UUID(str(payload["sub"]))
    except (TypeError, ValueError) as exc:
        raise UnauthorizedError("Token inválido.") from exc
    return payload


def generate_refresh_token() -> str:
    """Gera um refresh token opaco de alta entropia."""
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    """Hash SHA-256 do refresh token (o token bruto nunca é persistido)."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
