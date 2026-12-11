"""Endpoints de atendimentos (criação, consulta, edição, cancelamento,
pesquisa, linha do tempo e relacionamentos).

Todas as rotas exigem autenticação; qualquer usuário autenticado (OPERATOR ou
ADMIN) pode executar as operações — não há restrição baseada no responsável.
"""

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_pagination
from app.core.labels import TicketLabel
from app.db.session import get_db
from app.models.ticket import Ticket, TicketLocation, TicketStatus
from app.models.user import User
from app.schemas.common import Page, PaginationParams
from app.schemas.ticket import (
    TicketCancel,
    TicketComplete,
    TicketCreate,
    TicketMove,
    TicketMoveToSprint,
    TicketQuickSearchResponse,
    TicketRead,
    TicketReopen,
    TicketTransferSprint,
    TicketUpdate,
)
from app.schemas.ticket_event import TicketEventRead
from app.schemas.ticket_relation import RelatedTicketRead, TicketRelationCreate
from app.services import (
    ticket_event_service,
    ticket_flow_service,
    ticket_relation_service,
    ticket_service,
)

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.get("", response_model=Page[TicketRead])
def list_tickets(
    pagination: PaginationParams = Depends(get_pagination),
    search: str | None = Query(
        default=None,
        min_length=1,
        max_length=255,
        description="Pesquisa por número, cliente, CNPJ, solicitante ou descrição.",
    ),
    number: str | None = Query(
        default=None,
        min_length=1,
        max_length=30,
        description="Filtro parcial pelo número do atendimento.",
    ),
    requester: str | None = Query(
        default=None,
        min_length=1,
        max_length=200,
        description="Filtro parcial pelo nome do solicitante.",
    ),
    client_id: UUID | None = Query(default=None),
    sprint_id: UUID | None = Query(default=None),
    label: TicketLabel | None = Query(default=None, description="Etiqueta (código fixo)."),
    assignee_id: UUID | None = Query(default=None),
    status_filter: TicketStatus | None = Query(default=None, alias="status"),
    location: TicketLocation | None = Query(default=None),
    created_from: date | None = Query(default=None),
    created_to: date | None = Query(default=None),
    completed_from: date | None = Query(default=None),
    completed_to: date | None = Query(default=None),
    sort: str = Query(default="-created_at", max_length=40),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Page[TicketRead]:
    """Pesquisa global de atendimentos com filtros combináveis e paginação."""
    return ticket_service.list_tickets(
        db,
        page=pagination.page,
        limit=pagination.limit,
        search=search,
        number=number,
        requester=requester,
        client_id=client_id,
        sprint_id=sprint_id,
        label=label,
        assignee_id=assignee_id,
        status=status_filter,
        location=location,
        created_from=created_from,
        created_to=created_to,
        completed_from=completed_from,
        completed_to=completed_to,
        sort=sort,
    )


@router.get("/quick-search", response_model=TicketQuickSearchResponse)
def quick_search(
    q: str = Query(
        min_length=2,
        max_length=120,
        description="Termo da pesquisa rápida (número, cliente, solicitante ou descrição).",
    ),
    limit: int = Query(default=8, ge=1, le=10, description="Máximo de resultados rápidos."),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> TicketQuickSearchResponse:
    """Resultados rápidos e enxutos para o palette de pesquisa global."""
    return ticket_service.quick_search(db, term=q, limit=limit)


@router.post("", response_model=TicketRead, status_code=status.HTTP_201_CREATED)
def create_ticket(
    payload: TicketCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Ticket:
    """Cria um atendimento no backlog (número gerado automaticamente)."""
    return ticket_service.create_ticket(db, payload, user)


@router.get("/{ticket_id}", response_model=TicketRead)
def get_ticket(
    ticket_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Ticket:
    """Consulta os detalhes de um atendimento."""
    return ticket_service.get_ticket(db, ticket_id)


@router.put("/{ticket_id}", response_model=TicketRead)
def update_ticket(
    ticket_id: UUID,
    payload: TicketUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Ticket:
    """Edita cliente, solicitante, descrição, etiqueta e responsável."""
    return ticket_service.update_ticket(db, ticket_id, payload, user)


@router.post("/{ticket_id}/move-to-sprint", response_model=TicketRead)
def move_to_sprint(
    ticket_id: UUID,
    payload: TicketMoveToSprint,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Ticket:
    """Transfere um atendimento do backlog para uma Sprint aberta (inicia em TODO)."""
    return ticket_flow_service.move_to_sprint(db, ticket_id, payload, user)


@router.post("/{ticket_id}/move-to-backlog", response_model=TicketRead)
def move_to_backlog(
    ticket_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Ticket:
    """Retorna um atendimento de uma Sprint aberta ao backlog global."""
    return ticket_flow_service.move_to_backlog(db, ticket_id, user)


@router.post("/{ticket_id}/transfer-sprint", response_model=TicketRead)
def transfer_sprint(
    ticket_id: UUID,
    payload: TicketTransferSprint,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Ticket:
    """Transfere um atendimento entre duas Sprints abertas (recomeça em TODO)."""
    return ticket_flow_service.transfer_sprint(db, ticket_id, payload, user)


@router.post("/{ticket_id}/move", response_model=TicketRead)
def move_ticket(
    ticket_id: UUID,
    payload: TicketMove,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Ticket:
    """Move/reordena um card nas filas fixas do Kanban."""
    return ticket_flow_service.move_ticket(db, ticket_id, payload, user)


@router.post("/{ticket_id}/complete", response_model=TicketRead)
def complete_ticket(
    ticket_id: UUID,
    payload: TicketComplete,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Ticket:
    """Conclui um atendimento (data/usuário definidos pelo backend)."""
    return ticket_flow_service.complete_ticket(db, ticket_id, payload, user)


@router.post("/{ticket_id}/reopen", response_model=TicketRead)
def reopen_ticket(
    ticket_id: UUID,
    payload: TicketReopen,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Ticket:
    """Reabre um atendimento concluído para o backlog ou para TODO de uma Sprint."""
    return ticket_flow_service.reopen_ticket(db, ticket_id, payload, user)


@router.post("/{ticket_id}/cancel", response_model=TicketRead)
def cancel_ticket(
    ticket_id: UUID,
    payload: TicketCancel,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Ticket:
    """Cancela um atendimento (justificativa obrigatória; sem exclusão física)."""
    return ticket_service.cancel_ticket(db, ticket_id, payload, user)


@router.get("/{ticket_id}/events", response_model=Page[TicketEventRead])
def list_ticket_events(
    ticket_id: UUID,
    pagination: PaginationParams = Depends(get_pagination),
    order: str = Query(
        default="asc",
        pattern="^(asc|desc)$",
        description="Ordem da linha do tempo (padrão cronológica).",
    ),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Page[TicketEventRead]:
    """Linha do tempo / auditoria de um atendimento (somente leitura)."""
    return ticket_event_service.list_events(
        db, ticket_id, page=pagination.page, limit=pagination.limit, order=order
    )


@router.get("/{ticket_id}/relations", response_model=list[RelatedTicketRead])
def list_relations(
    ticket_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[RelatedTicketRead]:
    """Lista os atendimentos relacionados (podem ser de outros clientes)."""
    return ticket_relation_service.list_relations(db, ticket_id)


@router.post(
    "/{ticket_id}/relations",
    response_model=RelatedTicketRead,
    status_code=status.HTTP_201_CREATED,
)
def create_relation(
    ticket_id: UUID,
    payload: TicketRelationCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RelatedTicketRead:
    """Cria um vínculo entre dois atendimentos."""
    return ticket_relation_service.create_relation(db, ticket_id, payload, user)


@router.delete(
    "/{ticket_id}/relations/{relation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_relation(
    ticket_id: UUID,
    relation_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    """Remove um vínculo sem afetar o estado dos atendimentos."""
    ticket_relation_service.remove_relation(db, ticket_id, relation_id, user)
