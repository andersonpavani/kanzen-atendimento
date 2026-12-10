"""Hub de conexões WebSocket para entrega de notificações em tempo real.

O hub é apenas um acelerador: a fonte oficial é o PostgreSQL. A publicação é
feita após o commit da transação (ver `notification_service.publish_pending`),
de forma thread-safe, pois os endpoints síncronos do FastAPI executam em
threadpool.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any
from uuid import UUID

from fastapi import WebSocket

logger = logging.getLogger("kanzen.notifications.ws")


class NotificationHub:
    def __init__(self) -> None:
        self._loop: asyncio.AbstractEventLoop | None = None
        self._connections: dict[str, set[WebSocket]] = {}
        self._tasks: set[asyncio.Task[Any]] = set()

    # -- ciclo de vida ------------------------------------------------------
    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def unbind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        if self._loop is loop:
            self._loop = None

    # -- conexões -----------------------------------------------------------
    async def register(self, user_id: UUID | str, websocket: WebSocket) -> None:
        self._connections.setdefault(str(user_id), set()).add(websocket)

    def unregister(self, user_id: UUID | str, websocket: WebSocket) -> None:
        key = str(user_id)
        connections = self._connections.get(key)
        if connections is None:
            return
        connections.discard(websocket)
        if not connections:
            self._connections.pop(key, None)

    def connection_count(self, user_id: UUID | str) -> int:
        return len(self._connections.get(str(user_id), ()))

    # -- entrega ------------------------------------------------------------
    async def send_to_user(self, user_id: UUID | str, payload: dict[str, Any]) -> None:
        key = str(user_id)
        connections = list(self._connections.get(key, ()))
        for websocket in connections:
            try:
                await websocket.send_json(payload)
            except Exception:  # conexão caiu durante o envio
                logger.debug("Falha ao enviar notificação; removendo conexão.", exc_info=True)
                self.unregister(key, websocket)

    def publish_threadsafe(self, user_id: UUID | str, payload: dict[str, Any]) -> None:
        """Agenda a entrega no event loop da aplicação (após commit).

        Se não houver loop ativo (por exemplo, CLI/testes sem WebSocket), a
        notificação permanece apenas persistida — comportamento esperado.
        """
        loop = self._loop
        if loop is None or loop.is_closed():
            return

        def _schedule() -> None:
            task = loop.create_task(self.send_to_user(user_id, payload))
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)

        try:
            loop.call_soon_threadsafe(_schedule)
        except RuntimeError:  # loop encerrado entre a checagem e o agendamento
            logger.debug("Event loop indisponível para entrega em tempo real.")

    async def _close_user(self, user_id: UUID | str, code: int) -> None:
        key = str(user_id)
        for websocket in list(self._connections.get(key, ())):
            try:
                await websocket.close(code=code)
            except Exception:  # conexão já encerrada
                logger.debug("Falha ao encerrar WebSocket do usuário %s.", key, exc_info=True)
        self._connections.pop(key, None)

    def close_user_threadsafe(self, user_id: UUID | str, *, code: int = 4403) -> None:
        """Encerra todas as conexões de um usuário (ex.: desativação da conta).

        Executado no event loop da aplicação; sem loop ativo é um no-op (não há
        conexões para encerrar).
        """
        loop = self._loop
        if loop is None or loop.is_closed():
            return

        def _schedule() -> None:
            task = loop.create_task(self._close_user(user_id, code))
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)

        try:
            loop.call_soon_threadsafe(_schedule)
        except RuntimeError:
            logger.debug("Event loop indisponível para encerrar WebSocket.")


notification_hub = NotificationHub()

__all__ = ["NotificationHub", "notification_hub"]
