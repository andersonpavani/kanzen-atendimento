"""Endpoints de notificações internas (Fase 4).

Todas as operações usam exclusivamente o usuário autenticado: nunca há
`user_id` livre vindo do frontend.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_pagination
from app.db.session import get_db
from app.models.notification import Notification
from app.models.user import User
from app.schemas.common import Page, PaginationParams
from app.schemas.notification import MarkAllReadResult, NotificationRead, UnreadCount
from app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=Page[NotificationRead])
def list_notifications(
    pagination: PaginationParams = Depends(get_pagination),
    is_read: bool | None = Query(
        default=None, description="Filtra por lidas (true) ou não lidas (false)."
    ),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Page[NotificationRead]:
    """Lista apenas as notificações do usuário autenticado."""
    return notification_service.list_notifications(
        db, user, page=pagination.page, limit=pagination.limit, is_read=is_read
    )


@router.get("/unread-count", response_model=UnreadCount)
def unread_count(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> UnreadCount:
    """Quantidade de notificações não lidas do usuário autenticado."""
    return UnreadCount(count=notification_service.unread_count(db, user))


@router.post("/{notification_id}/read", response_model=NotificationRead)
def mark_read(
    notification_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Notification:
    """Marca uma notificação do próprio usuário como lida."""
    return notification_service.mark_read(db, notification_id, user)


@router.post("/read-all", response_model=MarkAllReadResult)
def mark_all_read(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MarkAllReadResult:
    """Marca todas as notificações não lidas do usuário autenticado."""
    updated = notification_service.mark_all_read(db, user)
    return MarkAllReadResult(updated=updated)
