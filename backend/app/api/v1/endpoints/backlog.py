"""Endpoint do backlog global de atendimentos.

O backlog é uma área global independente de sprints — não é uma sprint
especial. Nesta fase todo atendimento nasce aqui e permanece até ser movido
(posteriormente) ou cancelado.
"""

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_pagination
from app.core.labels import TicketLabel
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import Page, PaginationParams
from app.schemas.ticket import TicketRead
from app.services import ticket_service

router = APIRouter(prefix="/backlog", tags=["backlog"])


@router.get("", response_model=Page[TicketRead])
def list_backlog(
    pagination: PaginationParams = Depends(get_pagination),
    search: str | None = Query(
        default=None,
        min_length=1,
        max_length=255,
        description="Pesquisa por número, cliente, CNPJ, solicitante ou descrição.",
    ),
    label: TicketLabel | None = Query(default=None),
    assignee_id: UUID | None = Query(default=None),
    created_from: date | None = Query(default=None),
    created_to: date | None = Query(default=None),
    sort: str = Query(default="-created_at", max_length=40),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Page[TicketRead]:
    """Lista os atendimentos ativos que estão no backlog global."""
    return ticket_service.list_backlog(
        db,
        page=pagination.page,
        limit=pagination.limit,
        search=search,
        label=label,
        assignee_id=assignee_id,
        created_from=created_from,
        created_to=created_to,
        sort=sort,
    )
