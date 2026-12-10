"""Endpoints de comentários dos atendimentos (Fase 4)."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_pagination
from app.db.session import get_db
from app.models.ticket_comment import TicketComment
from app.models.user import User
from app.schemas.comment import CommentCreate, CommentRead, CommentUpdate
from app.schemas.common import Page, PaginationParams
from app.services import comment_service

router = APIRouter(tags=["comments"])


@router.get("/tickets/{ticket_id}/comments", response_model=Page[CommentRead])
def list_comments(
    ticket_id: UUID,
    pagination: PaginationParams = Depends(get_pagination),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Page[CommentRead]:
    """Comentários ativos do atendimento (ordem cronológica, paginados)."""
    return comment_service.list_comments(
        db, ticket_id, page=pagination.page, limit=pagination.limit
    )


@router.post(
    "/tickets/{ticket_id}/comments",
    response_model=CommentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_comment(
    ticket_id: UUID,
    payload: CommentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TicketComment:
    """Cria um comentário; qualquer usuário autenticado pode comentar."""
    return comment_service.create_comment(db, ticket_id, payload, user)


@router.put("/comments/{comment_id}", response_model=CommentRead)
def update_comment(
    comment_id: UUID,
    payload: CommentUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TicketComment:
    """Edita o próprio comentário (sem exceção administrativa)."""
    return comment_service.update_comment(db, comment_id, payload, user)


@router.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comment(
    comment_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    """Exclui logicamente o próprio comentário."""
    comment_service.delete_comment(db, comment_id, user)
