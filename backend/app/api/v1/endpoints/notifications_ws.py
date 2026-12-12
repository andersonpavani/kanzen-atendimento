"""WebSocket autenticado de notificações (Fase 4).

Estratégia de autenticação (sem token em URL):
1. o cliente abre o WebSocket e envia, como PRIMEIRA mensagem, um JSON
   `{"type": "auth", "token": "<access token JWT>"}`;
2. o servidor valida o JWT com o mesmo mecanismo da API, carrega o usuário,
   exige que esteja ativo e só então associa a conexão ao usuário;
3. a conexão é encerrada se a autenticação não ocorrer no prazo configurado.

A origem é validada contra `CORS_ORIGINS` quando o navegador a envia. O cliente
nunca escolhe o usuário ao qual se conectar — ele é derivado do token.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from urllib.parse import urlsplit

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import decode_access_token
from app.db.session import SessionLocal
from app.models.user import User
from app.realtime.hub import notification_hub

logger = logging.getLogger("kanzen.notifications.ws")
router = APIRouter(prefix="/ws", tags=["websocket"])

WS_UNAUTHORIZED = 4401
WS_FORBIDDEN = 4403
WS_AUTH_TIMEOUT = 4408
WS_HEARTBEAT_TIMEOUT = 4408
WS_SESSION_EXPIRED = 4408


class _WsAuthError(Exception):
    def __init__(self, code: int) -> None:
        self.code = code


def _authenticate(token: str) -> tuple[User, float]:
    """Valida o token e devolve o usuário ativo e o instante de expiração."""
    try:
        payload = decode_access_token(token)
        expires_at = float(payload["exp"])
    except Exception as exc:
        raise _WsAuthError(WS_UNAUTHORIZED) from exc

    with SessionLocal() as db:
        user = db.get(User, payload["sub"])
        if user is None:
            raise _WsAuthError(WS_UNAUTHORIZED)
        if not user.is_active:
            raise _WsAuthError(WS_FORBIDDEN)
        # Desanexa o usuário da sessão antes de fechá-la (atributos já carregados).
        db.expunge(user)
        return user, expires_at


def _is_active(user_id) -> bool:
    with SessionLocal() as db:
        active = db.scalar(select(User.is_active).where(User.id == user_id))
        return bool(active)


def _session_expired(expires_at: float) -> bool:
    return time.time() >= expires_at


def _origin_allowed(websocket: WebSocket, allowed_origins: list[str]) -> bool:
    """Aceita origens configuradas e a própria origem do host da aplicação.

    A aplicação é servida no mesmo host do frontend (Nginx faz proxy de /api).
    Aceitar o próprio Host evita que uma pequena divergência em CORS_ORIGINS
    (por exemplo, http/https, porta ou domínio interno do proxy) derrube apenas
    o WebSocket, mantendo a proteção contra cross-site WebSocket hijacking.
    """
    origin = websocket.headers.get("origin")
    if origin is None:
        return True
    if origin in allowed_origins:
        return True

    host = websocket.headers.get("host")
    if not host:
        return False
    try:
        origin_url = urlsplit(origin)
        host_url = urlsplit(f"//{host}")
    except ValueError:
        return False
    return (
        origin_url.scheme in {"http", "https"}
        and bool(origin_url.netloc)
        and origin_url.netloc == host_url.netloc
    )


@router.websocket("/notifications")
async def notifications_websocket(websocket: WebSocket) -> None:
    settings = get_settings()

    origin = websocket.headers.get("origin")
    if not _origin_allowed(websocket, settings.cors_origins_list):
        logger.warning(
            "WebSocket recusado por origem não permitida: origin=%r host=%r",
            origin,
            websocket.headers.get("host"),
        )
        await websocket.close(code=WS_FORBIDDEN)
        return

    await websocket.accept()

    user: User | None = None
    expires_at: float | None = None
    try:
        try:
            first_message = await asyncio.wait_for(
                websocket.receive_json(), timeout=settings.ws_auth_timeout_seconds
            )
        except (TimeoutError, ValueError):
            await websocket.close(code=WS_AUTH_TIMEOUT)
            return

        if not isinstance(first_message, dict) or first_message.get("type") != "auth":
            await websocket.close(code=WS_UNAUTHORIZED)
            return
        token = first_message.get("token")
        if not isinstance(token, str) or not token:
            await websocket.close(code=WS_UNAUTHORIZED)
            return

        try:
            user, expires_at = _authenticate(token)
        except _WsAuthError as exc:
            await websocket.close(code=exc.code)
            return

        await notification_hub.register(user.id, websocket)
        await websocket.send_json({"type": "auth_ok", "user_id": str(user.id)})

        while True:
            # A conexão nunca sobrevive ao access token que a autenticou.
            if _session_expired(expires_at):
                with contextlib.suppress(Exception):
                    await websocket.close(code=WS_SESSION_EXPIRED)
                break

            timeout = min(
                settings.ws_heartbeat_timeout_seconds,
                max(0.1, expires_at - time.time()),
            )
            try:
                message = await asyncio.wait_for(websocket.receive_json(), timeout=timeout)
            except TimeoutError:
                with contextlib.suppress(Exception):
                    await websocket.close(code=WS_HEARTBEAT_TIMEOUT)
                break

            if isinstance(message, dict) and message.get("type") == "ping":
                if not _is_active(user.id):
                    with contextlib.suppress(Exception):
                        await websocket.close(code=WS_FORBIDDEN)
                    break
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    except Exception:  # pragma: no cover - encerramentos inesperados
        logger.exception("Erro inesperado no WebSocket de notificações.")
        with contextlib.suppress(Exception):
            await websocket.close(code=1011)
    finally:
        if user is not None:
            notification_hub.unregister(user.id, websocket)
