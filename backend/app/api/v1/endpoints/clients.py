"""Endpoints de cadastro de clientes."""

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_pagination
from app.core.labels import TicketLabel
from app.db.session import get_db
from app.models.client import Client
from app.models.ticket import TicketStatus
from app.models.user import User
from app.schemas.client import ClientCreate, ClientRead, ClientStatusUpdate, ClientUpdate
from app.schemas.common import Page, PaginationParams
from app.schemas.ticket import RequesterSuggestions, TicketRead
from app.services import client_service, ticket_service

router = APIRouter(prefix="/clients", tags=["clients"])


@router.get("", response_model=Page[ClientRead])
def list_clients(
    pagination: PaginationParams = Depends(get_pagination),
    search: str | None = Query(
        default=None,
        min_length=1,
        max_length=255,
        description="Pesquisa por razão social, nome fantasia ou CNPJ.",
    ),
    is_active: bool | None = Query(default=None, description="Filtra por situação."),
    sort: str = Query(default="-created_at", max_length=40),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Page[ClientRead]:
    """Lista clientes com pesquisa, filtro de situação, ordenação e paginação."""
    return client_service.list_clients(
        db,
        page=pagination.page,
        limit=pagination.limit,
        search=search,
        is_active=is_active,
        sort=sort,
    )


@router.get("/{client_id}", response_model=ClientRead)
def get_client(
    client_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Client:
    """Consulta um cliente pelo identificador."""
    return client_service.get_client(db, client_id)


@router.post("", response_model=ClientRead, status_code=status.HTTP_201_CREATED)
def create_client(
    payload: ClientCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Client:
    """Cadastra um cliente (validação de CNPJ no backend)."""
    return client_service.create_client(db, payload)


@router.put("/{client_id}", response_model=ClientRead)
def update_client(
    client_id: UUID,
    payload: ClientUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Client:
    """Atualiza um cliente (PUT)."""
    return client_service.update_client(db, client_id, payload)


@router.patch("/{client_id}/status", response_model=ClientRead)
def update_client_status(
    client_id: UUID,
    payload: ClientStatusUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Client:
    """Ativa/desativa um cliente (exclusão física não é permitida)."""
    return client_service.set_client_status(db, client_id, payload.is_active)


@router.get("/{client_id}/requesters", response_model=RequesterSuggestions)
def list_requesters(
    client_id: UUID,
    q: str | None = Query(
        default=None,
        max_length=200,
        description="Pesquisa parcial por nome (não diferencia maiúsculas/minúsculas).",
    ),
    limit: int = Query(default=10, ge=1, le=50, description="Máximo de sugestões."),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> RequesterSuggestions:
    """Sugestões de solicitantes usados anteriormente neste cliente.

    Não existe cadastro próprio de contatos: o histórico vem dos atendimentos.
    """
    return RequesterSuggestions(
        items=ticket_service.suggest_requesters(db, client_id, query=q, limit=limit)
    )


@router.get("/{client_id}/tickets", response_model=Page[TicketRead])
def list_client_tickets(
    client_id: UUID,
    pagination: PaginationParams = Depends(get_pagination),
    search: str | None = Query(default=None, min_length=1, max_length=255),
    label: TicketLabel | None = Query(default=None),
    assignee_id: UUID | None = Query(default=None),
    status_filter: TicketStatus | None = Query(default=None, alias="status"),
    created_from: date | None = Query(default=None),
    created_to: date | None = Query(default=None),
    completed_from: date | None = Query(default=None),
    completed_to: date | None = Query(default=None),
    include_cancelled: bool = Query(
        default=False, description="Inclui atendimentos cancelados no histórico."
    ),
    sort: str = Query(default="-created_at", max_length=40),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Page[TicketRead]:
    """Histórico de atendimentos de um cliente (pesquisa, filtros e ordenação)."""
    return ticket_service.list_client_tickets(
        db,
        client_id,
        page=pagination.page,
        limit=pagination.limit,
        search=search,
        label=label,
        assignee_id=assignee_id,
        status=status_filter,
        created_from=created_from,
        created_to=created_to,
        completed_from=completed_from,
        completed_to=completed_to,
        include_cancelled=include_cancelled,
        sort=sort,
    )
