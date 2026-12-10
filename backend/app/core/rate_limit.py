"""Limitação de tentativas de login (proteção contra força bruta).

A aplicação é monolítica e executa um único processo Uvicorn (o hub de
notificações e este limitador são em memória). A janela é deslizante: cada
falha de autenticação é registrada e expira após `window_seconds`.

Regras:
* por combinação IP + e-mail (evita atacar uma conta específica);
* por IP (evita varredura de muitas contas a partir do mesmo host).

Um login bem-sucedido limpa o contador daquela conta. A limitação não é
aplicada a usuários já autenticados.
"""

from __future__ import annotations

import threading
import time
from collections import deque

from fastapi import Request

from app.core.config import get_settings


class SlidingWindowRateLimiter:
    """Contador de falhas por chave em uma janela deslizante."""

    def __init__(self, limit: int, window_seconds: int) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._failures: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        entries = self._failures.get(key)
        if entries is None:
            entries = deque()
            self._failures[key] = entries
        cutoff = now - self.window_seconds
        while entries and entries[0] <= cutoff:
            entries.popleft()
        return entries

    def retry_after(self, key: str) -> int | None:
        """Segundos restantes de bloqueio, ou `None` se ainda pode tentar."""
        now = time.monotonic()
        with self._lock:
            entries = self._prune(key, now)
            if len(entries) < self.limit:
                return None
            return max(1, int(self.window_seconds - (now - entries[0])) + 1)

    def record_failure(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            entries = self._prune(key, now)
            entries.append(now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def reset_all(self) -> None:
        with self._lock:
            self._failures.clear()

    def size(self) -> int:
        with self._lock:
            return len(self._failures)


_settings = get_settings()
login_account_limiter = SlidingWindowRateLimiter(
    limit=_settings.login_rate_limit_attempts,
    window_seconds=_settings.login_rate_limit_window_seconds,
)
login_ip_limiter = SlidingWindowRateLimiter(
    limit=_settings.login_rate_limit_ip_attempts,
    window_seconds=_settings.login_rate_limit_window_seconds,
)


def client_ip(request: Request) -> str:
    """IP do cliente (Uvicorn aplica `X-Forwarded-For` quando configurado)."""
    if request.client is None:
        return "unknown"
    return request.client.host


def login_keys(request: Request, email: str) -> tuple[str, str]:
    """Chaves de limitação: conta (IP + e-mail normalizado) e IP."""
    ip = client_ip(request)
    normalized = email.strip().lower()
    return f"{ip}:{normalized}", f"ip:{ip}"


def reset_login_rate_limits() -> None:
    """Limpa os contadores (usado em testes e em manutenção)."""
    login_account_limiter.reset_all()
    login_ip_limiter.reset_all()


__all__ = [
    "SlidingWindowRateLimiter",
    "client_ip",
    "login_account_limiter",
    "login_ip_limiter",
    "login_keys",
    "reset_login_rate_limits",
]
