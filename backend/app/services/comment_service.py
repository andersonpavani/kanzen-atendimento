"""Serviço de comentários dos atendimentos (Fase 4).

As operações de comentário e auditoria são atômicas (mesma transação). A
exclusão é lógica; o conteúdo permanece no banco para rastreabilidade.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.models.ticket import TicketEventType
from app.models.ticket_comment import TicketComment
from app.models.user import User
from app.schemas.comment import CommentCreate, CommentRead, CommentUpdate
from app.schemas.common import Page, paginate
from app.services import notification_service, ticket_event_service, ticket_service


def _get_active_comment(db: Session, comment_id: UUID) -> TicketComment:
    comment = db.scalar(
        select(TicketComment).where(TicketComment.id == comment_id).with_for_update()
    )
    if comment is None:
        raise NotFoundError("Comentário não encontrado.")
    return comment


def _ensure_author(comment: TicketComment, user: User) -> None:
    if comment.user_id != user.id:
        raise ForbiddenError("Somente o autor pode alterar este comentário.")


def list_comments(
    db: Session,
    ticket_id: UUID,
    *,
    page: int,
    limit: int,
) -> Page[CommentRead]:
    """Comentários ativos do atendimento, em ordem cronológica crescente."""
    ticket_service.get_ticket(db, ticket_id)
    conditions = [
        TicketComment.ticket_id == ticket_id,
        TicketComment.deleted_at.is_(None),
    ]
    total = int(db.scalar(select(func.count()).select_from(TicketComment).where(*conditions)) or 0)
    stmt = (
        select(TicketComment)
        .where(*conditions)
        .order_by(TicketComment.created_at.asc(), TicketComment.id.asc())
        .offset((page - 1) * limit)
        .limit(limit)
    )
    items = list(db.scalars(stmt).all())
    return paginate(items, total=total, page=page, limit=limit)


def create_comment(
    db: Session,
    ticket_id: UUID,
    payload: CommentCreate,
    user: User,
) -> TicketComment:
    ticket = ticket_service.get_ticket(db, ticket_id)
    now = datetime.now(UTC)
    comment = TicketComment(
        ticket_id=ticket.id,
        user_id=user.id,
        content=payload.content,
        created_at=now,
        updated_at=now,
    )
    db.add(comment)
    try:
        db.flush()
        ticket_event_service.record_event(
            db,
            ticket_id=ticket.id,
            event_type=TicketEventType.TICKET_COMMENT_CREATED,
            user_id=user.id,
            new_values={
                "comment_id": str(comment.id),
                "user_id": str(user.id),
                "user_name": user.name,
                "content": comment.content,
            },
            metadata={"comment_id": str(comment.id)},
        )
        notification_service.notify_new_comment(db, ticket, comment_id=comment.id, actor_id=user.id)
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(comment)
    return comment


def update_comment(
    db: Session,
    comment_id: UUID,
    payload: CommentUpdate,
    user: User,
) -> TicketComment:
    comment = _get_active_comment(db, comment_id)
    if comment.deleted_at is not None:
        raise ConflictError("Comentário excluído não pode ser editado.")
    _ensure_author(comment, user)

    old_content = comment.content
    comment.content = payload.content
    comment.updated_at = datetime.now(UTC)

    ticket_event_service.record_event(
        db,
        ticket_id=comment.ticket_id,
        event_type=TicketEventType.TICKET_COMMENT_UPDATED,
        user_id=user.id,
        old_values={"comment_id": str(comment.id), "content": old_content},
        new_values={"comment_id": str(comment.id), "content": comment.content},
        metadata={"comment_id": str(comment.id)},
    )
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(comment)
    return comment


def delete_comment(db: Session, comment_id: UUID, user: User) -> None:
    comment = _get_active_comment(db, comment_id)
    if comment.deleted_at is not None:
        raise ConflictError("Comentário já excluído.")
    _ensure_author(comment, user)

    now = datetime.now(UTC)
    comment.deleted_at = now

    # O conteúdo antigo é preservado na auditoria; a linha do tempo/interface
    # não o reapresenta desnecessariamente.
    ticket_event_service.record_event(
        db,
        ticket_id=comment.ticket_id,
        event_type=TicketEventType.TICKET_COMMENT_DELETED,
        user_id=user.id,
        old_values={
            "comment_id": str(comment.id),
            "user_id": str(comment.user_id),
            "content": comment.content,
        },
        metadata={"comment_id": str(comment.id), "deleted_at": now.isoformat()},
    )
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise


__all__ = ["create_comment", "delete_comment", "list_comments", "update_comment"]
