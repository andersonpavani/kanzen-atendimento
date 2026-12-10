"""Serviço de notificações internas (Fase 4).

Regras implementadas (e nenhuma além delas):
* atribuição de responsável → notifica o novo responsável;
* novo comentário → notifica o responsável atual.

As notificações são criadas na mesma transação da operação de origem e
publicadas por WebSocket somente após o commit. Se não houver conexão, a
notificação permanece persistida (fonte oficial).
"""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.notification import Notification, NotificationType
from app.models.ticket import Ticket
from app.models.user import User
from app.realtime.hub import notification_hub
from app.schemas.common import Page, paginate
from app.schemas.notification import NotificationRead

logger = logging.getLogger("kanzen.notifications")

PENDING_KEY = "kanzen_pending_notifications"


# ---------------------------------------------------------------------------
# Criação
# ---------------------------------------------------------------------------


def create_notification(
    db: Session,
    *,
    user_id: UUID,
    ticket_id: UUID | None,
    type: NotificationType,
    title: str,
    message: str,
    metadata: dict[str, Any] | None = None,
) -> Notification:
    """Adiciona a notificação à transação corrente (sem commit)."""
    notification = Notification(
        id=uuid.uuid4(),
        user_id=user_id,
        ticket_id=ticket_id,
        type=type,
        title=title,
        message=message,
        event_metadata=metadata,
        created_at=datetime.now(UTC),
    )
    db.add(notification)
    # A publicação em tempo real ocorre apenas no after_commit da sessão.
    db.info.setdefault(PENDING_KEY, []).append(notification)
    return notification


def notify_assignment(
    db: Session,
    ticket: Ticket,
    *,
    old_assignee_id: UUID | None,
    new_assignee_id: UUID | None,
    actor_id: UUID,
) -> Notification | None:
    """Notifica o novo responsável, respeitando as exceções da especificação."""
    if new_assignee_id is None:
        return None
    if old_assignee_id == new_assignee_id:
        return None
    if new_assignee_id == actor_id:
        # O próprio usuário que executou a atribuição não é notificado.
        return None
    return create_notification(
        db,
        user_id=new_assignee_id,
        ticket_id=ticket.id,
        type=NotificationType.TICKET_ASSIGNED,
        title="Atendimento atribuído a você",
        message=f"Você foi atribuído ao atendimento {ticket.number}.",
        metadata={"ticket_number": ticket.number},
    )


def notify_new_comment(
    db: Session,
    ticket: Ticket,
    *,
    comment_id: UUID,
    actor_id: UUID,
) -> Notification | None:
    """Notifica o responsável atual do atendimento sobre um novo comentário."""
    if ticket.assignee_id is None or ticket.assignee_id == actor_id:
        return None
    return create_notification(
        db,
        user_id=ticket.assignee_id,
        ticket_id=ticket.id,
        type=NotificationType.TICKET_NEW_COMMENT,
        title="Novo comentário em atendimento",
        message=f"Novo comentário no atendimento {ticket.number}.",
        metadata={
            "ticket_number": ticket.number,
            "comment_id": str(comment_id),
        },
    )


# ---------------------------------------------------------------------------
# Publicação pós-commit
# ---------------------------------------------------------------------------


def publish_pending(db: Session) -> None:
    """Publica as notificações pendentes da sessão após o commit.

    Registrado como listener `after_commit` em `app.db.session`. Não lança
    exceções: falhas de tempo real nunca devem comprometer a operação principal.
    """
    pending = db.info.pop(PENDING_KEY, [])
    for notification in pending:
        try:
            payload = {
                "type": "notification",
                "notification": NotificationRead.model_validate(notification).model_dump(
                    mode="json", by_alias=True
                ),
            }
            notification_hub.publish_threadsafe(notification.user_id, payload)
        except Exception:  # pragma: no cover - proteção defensiva
            logger.exception("Falha ao publicar notificação em tempo real.")


def discard_pending(db: Session) -> None:
    db.info.pop(PENDING_KEY, None)


# ---------------------------------------------------------------------------
# Consulta e leitura
# ---------------------------------------------------------------------------


def list_notifications(
    db: Session,
    user: User,
    *,
    page: int,
    limit: int,
    is_read: bool | None = None,
) -> Page[NotificationRead]:
    conditions = [Notification.user_id == user.id]
    if is_read is True:
        conditions.append(Notification.read_at.is_not(None))
    elif is_read is False:
        conditions.append(Notification.read_at.is_(None))

    total = int(db.scalar(select(func.count()).select_from(Notification).where(*conditions)) or 0)
    stmt = (
        select(Notification)
        .where(*conditions)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    )
    items = list(db.scalars(stmt).all())
    return paginate(items, total=total, page=page, limit=limit)


def unread_count(db: Session, user: User) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        )
        or 0
    )


def mark_read(db: Session, notification_id: UUID, user: User) -> Notification:
    notification = db.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == user.id,
        )
    )
    if notification is None:
        # Não revela a existência de notificações de terceiros.
        raise NotFoundError("Notificação não encontrada.")
    if notification.read_at is None:
        notification.read_at = datetime.now(UTC)
        db.commit()
    return notification


def mark_all_read(db: Session, user: User) -> int:
    result = db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
    )
    db.commit()
    return int(result.rowcount or 0)


__all__ = [
    "create_notification",
    "discard_pending",
    "list_notifications",
    "mark_all_read",
    "mark_read",
    "notify_assignment",
    "notify_new_comment",
    "publish_pending",
    "unread_count",
]
