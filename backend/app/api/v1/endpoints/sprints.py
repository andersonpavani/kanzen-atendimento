"""Endpoints de Sprints e do quadro Kanban.

Criação, edição, encerramento e exclusão são restritos a ADMIN. A consulta de
Sprints/quadros e a auditoria são permitidas a qualquer usuário autenticado.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_pagination, require_admin
from app.db.session import get_db
from app.models.sprint import SprintStatus
from app.models.user import User
from app.schemas.common import Page, PaginationParams
from app.schemas.sprint import (
    SprintBoard,
    SprintCreate,
    SprintEventRead,
    SprintRead,
    SprintUpdate,
)
from app.services import sprint_event_service, sprint_service

router = APIRouter(prefix="/sprints", tags=["sprints"])


@router.get("", response_model=Page[SprintRead])
def list_sprints(
    pagination: PaginationParams = Depends(get_pagination),
    status_filter: SprintStatus | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, min_length=1, max_length=255),
    sort: str = Query(default="-created_at", max_length=40),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Page[SprintRead]:
    """Lista Sprints com filtro por situação e contadores de atendimentos."""
    return sprint_service.list_sprints(
        db,
        page=pagination.page,
        limit=pagination.limit,
        status=status_filter,
        search=search,
        sort=sort,
    )


@router.post("", response_model=SprintRead, status_code=status.HTTP_201_CREATED)
def create_sprint(
    payload: SprintCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> SprintRead:
    """Cria uma Sprint aberta (somente ADMIN)."""
    return sprint_service.create_sprint(db, payload, user)


@router.get("/{sprint_id}", response_model=SprintRead)
def get_sprint(
    sprint_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> SprintRead:
    """Consulta os detalhes de uma Sprint."""
    return sprint_service.get_sprint_read(db, sprint_id)


@router.put("/{sprint_id}", response_model=SprintRead)
def update_sprint(
    sprint_id: UUID,
    payload: SprintUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> SprintRead:
    """Edita nome/descrição de uma Sprint aberta (somente ADMIN)."""
    return sprint_service.update_sprint(db, sprint_id, payload, user)


@router.post("/{sprint_id}/close", response_model=SprintRead)
def close_sprint(
    sprint_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> SprintRead:
    """Encerra uma Sprint sem transferências automáticas (somente ADMIN)."""
    return sprint_service.close_sprint(db, sprint_id, user)


@router.delete("/{sprint_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_sprint(
    sprint_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> None:
    """Exclui uma Sprint sem atendimentos associados (somente ADMIN)."""
    sprint_service.delete_sprint(db, sprint_id, user)


@router.get("/{sprint_id}/board", response_model=SprintBoard)
def get_board(
    sprint_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> SprintBoard:
    """Quadro Kanban com as cinco filas fixas e os cards ordenados."""
    return sprint_service.get_board(db, sprint_id)


@router.get("/{sprint_id}/events", response_model=Page[SprintEventRead])
def list_sprint_events(
    sprint_id: UUID,
    pagination: PaginationParams = Depends(get_pagination),
    order: str = Query(default="asc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Page[SprintEventRead]:
    """Auditoria das operações da Sprint (somente leitura)."""
    return sprint_event_service.list_events(
        db, sprint_id, page=pagination.page, limit=pagination.limit, order=order
    )
