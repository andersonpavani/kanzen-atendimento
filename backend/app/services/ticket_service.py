"""Serviços de atendimentos (tickets) — regras de negócio da Fase 2."""

from datetime import UTC, date, datetime, time, timedelta
from enum import Enum
from typing import Any
from uuid import UUID

from sqlalchemy import case, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, UnprocessableError
from app.core.labels import TicketLabel
from app.models.client import Client
from app.models.sprint import Sprint, SprintStatus
from app.models.ticket import Ticket, TicketEventType, TicketLocation, TicketStatus
from app.models.ticket_sequence import TicketSequence
from app.models.user import User
from app.schemas.common import Page, paginate
from app.schemas.refs import ClientRef, SprintRef, UserRef
from app.schemas.ticket import (
    TicketCancel,
    TicketCreate,
    TicketQuickSearchResponse,
    TicketRead,
    TicketSearchItem,
    TicketUpdate,
)
from app.services import notification_service, ticket_event_service
from app.utils.search import (
    build_snippet,
    escape_like,
    normalize_term,
    only_digits,
    search_like,
)

# Ordenações permitidas (whitelist — nunca interpolação de string na query).
SORTABLE_COLUMNS = {
    "number": Ticket.number,
    "created_at": Ticket.created_at,
    "updated_at": Ticket.updated_at,
    "label": Ticket.label,
    "status": Ticket.status,
    "requester": Ticket.requester,
    "client": Client.legal_name,
}


def _ilike(column: Any, term: str) -> Any:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return column.ilike(f"%{escaped}%", escape="\\")


def _day_start(value: date) -> datetime:
    return datetime.combine(value, time.min, tzinfo=UTC)


def _day_end(value: date) -> datetime:
    """Início do dia seguinte (limite superior exclusivo)."""
    return datetime.combine(value + timedelta(days=1), time.min, tzinfo=UTC)


# ---------------------------------------------------------------------------
# Numeração
# ---------------------------------------------------------------------------


def next_sequence_number(db: Session, year: int | None = None) -> tuple[int, int]:
    """Retorna `(ano, próximo número)` da sequência anual.

    Usa `INSERT ... ON CONFLICT DO UPDATE ... RETURNING`, que trava a linha do
    ano até o commit: operações concorrentes são serializadas e nunca geram
    duplicidade. A sequência nunca é reduzida, portanto números de atendimentos
    cancelados ou excluídos nunca são reutilizados.
    """
    target_year = year if year is not None else datetime.now(UTC).year
    stmt = (
        insert(TicketSequence)
        .values(year=target_year, last_number=1)
        .on_conflict_do_update(
            index_elements=[TicketSequence.year],
            set_={"last_number": TicketSequence.last_number + 1},
        )
        .returning(TicketSequence.last_number)
    )
    return target_year, int(db.execute(stmt).scalar_one())


def generate_ticket_number(db: Session, year: int | None = None) -> tuple[str, int, int]:
    """Gera o número `ATD-AAAA-NNNNNN` e devolve `(número, ano, sequência)`."""
    target_year, sequence = next_sequence_number(db, year)
    return f"ATD-{target_year}-{sequence:06d}", target_year, sequence


# ---------------------------------------------------------------------------
# Consulta e validação de referências
# ---------------------------------------------------------------------------


def get_ticket(db: Session, ticket_id: UUID) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise NotFoundError("Atendimento não encontrado.")
    return ticket


def _get_ticket_locked(db: Session, ticket_id: UUID) -> Ticket:
    """Trava a linha do atendimento para edição/cancelamento concorrentes.

    A ordem de locks do sistema é sempre ticket → Sprint (quando aplicável),
    evitando deadlocks com as movimentações do Kanban.
    """
    ticket = db.scalar(select(Ticket).where(Ticket.id == ticket_id).with_for_update())
    if ticket is None:
        raise NotFoundError("Atendimento não encontrado.")
    return ticket


def _resolve_active_client(db: Session, client_id: UUID) -> Client:
    client = db.get(Client, client_id)
    if client is None:
        raise NotFoundError("Cliente não encontrado.")
    if not client.is_active:
        raise UnprocessableError("Não é permitido cadastrar atendimento para cliente inativo.")
    return client


def _resolve_active_user(db: Session, user_id: UUID) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("Usuário não encontrado.")
    if not user.is_active:
        raise UnprocessableError("Responsável deve ser um usuário ativo.")
    return user


def _value(value: Any) -> Any:
    """`Enum.value` ou a própria string (colunas VARCHAR)."""
    return value.value if isinstance(value, Enum) else value


def _user_ref(user: User | None) -> dict[str, Any] | None:
    if user is None:
        return None
    return {"id": str(user.id), "name": user.name}


# ---------------------------------------------------------------------------
# Criação
# ---------------------------------------------------------------------------


def create_ticket(db: Session, payload: TicketCreate, user: User) -> Ticket:
    """Cria um atendimento no backlog com número gerado pelo backend."""
    client = _resolve_active_client(db, payload.client_id)
    assignee = _resolve_active_user(db, payload.assignee_id) if payload.assignee_id else None

    number, year, sequence = generate_ticket_number(db)
    ticket = Ticket(
        number=number,
        sequence_year=year,
        sequence_number=sequence,
        client_id=client.id,
        requester=payload.requester,
        description=payload.description,
        label=payload.label,
        assignee_id=assignee.id if assignee else None,
        location=TicketLocation.BACKLOG,
        status=TicketStatus.BACKLOG,
        created_by_id=user.id,
    )
    db.add(ticket)

    try:
        # Materializa o id do atendimento antes de gravar o evento.
        db.flush()
        ticket_event_service.record_event(
            db,
            ticket_id=ticket.id,
            event_type=TicketEventType.TICKET_CREATED,
            user_id=user.id,
            new_values={
                "number": number,
                "client_id": str(client.id),
                "client_name": client.legal_name,
                "requester": payload.requester,
                "label": payload.label.value,
                "assignee_id": str(assignee.id) if assignee else None,
                "assignee_name": assignee.name if assignee else None,
                "location": TicketLocation.BACKLOG.value,
                "status": TicketStatus.BACKLOG.value,
            },
        )
        if assignee is not None:
            notification_service.notify_assignment(
                db,
                ticket,
                old_assignee_id=None,
                new_assignee_id=assignee.id,
                actor_id=user.id,
            )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Não foi possível criar o atendimento.") from exc

    db.refresh(ticket)
    return ticket


# ---------------------------------------------------------------------------
# Edição
# ---------------------------------------------------------------------------


def update_ticket(db: Session, ticket_id: UUID, payload: TicketUpdate, user: User) -> Ticket:
    """Edita cliente, solicitante, descrição, etiqueta e responsável.

    Número, localização e situação **não** são alteráveis por aqui. Somente os
    campos efetivamente modificados geram eventos de auditoria.
    """
    ticket = _get_ticket_locked(db, ticket_id)

    changes: dict[str, tuple[Any, Any]] = {}

    if payload.client_id != ticket.client_id:
        changes["client"] = (ticket.client, _resolve_active_client(db, payload.client_id))

    if payload.requester != ticket.requester:
        changes["requester"] = (ticket.requester, payload.requester)

    if payload.description != ticket.description:
        changes["description"] = (ticket.description, payload.description)

    if payload.label != ticket.label:
        changes["label"] = (ticket.label, payload.label)

    if payload.assignee_id != ticket.assignee_id:
        new_assignee = (
            _resolve_active_user(db, payload.assignee_id) if payload.assignee_id else None
        )
        changes["assignee"] = (ticket.assignee, new_assignee)

    if not changes:
        # Nenhuma alteração efetiva: não grava evento nem altera `updated_at`.
        return ticket

    old_client = changes.get("client", (None, None))[0]
    new_client = changes.get("client", (None, None))[1]
    old_assignee = changes.get("assignee", (None, None))[0]
    new_assignee = changes.get("assignee", (None, None))[1]

    # Eventos específicos (etiqueta/responsável) + evento genérico do restante.
    if "label" in changes:
        ticket_event_service.record_event(
            db,
            ticket_id=ticket.id,
            event_type=TicketEventType.TICKET_LABEL_CHANGED,
            user_id=user.id,
            old_values={"label": _value(changes["label"][0])},
            new_values={"label": _value(changes["label"][1])},
        )

    if "assignee" in changes:
        ticket_event_service.record_event(
            db,
            ticket_id=ticket.id,
            event_type=TicketEventType.TICKET_ASSIGNEE_CHANGED,
            user_id=user.id,
            old_values={"assignee": _user_ref(old_assignee)},
            new_values={"assignee": _user_ref(new_assignee)},
        )
        notification_service.notify_assignment(
            db,
            ticket,
            old_assignee_id=old_assignee.id if old_assignee else None,
            new_assignee_id=new_assignee.id if new_assignee else None,
            actor_id=user.id,
        )

    generic_old: dict[str, Any] = {}
    generic_new: dict[str, Any] = {}
    if "client" in changes:
        generic_old["client_id"] = str(old_client.id)
        generic_old["client_name"] = old_client.legal_name
        generic_new["client_id"] = str(new_client.id)
        generic_new["client_name"] = new_client.legal_name
    if "requester" in changes:
        generic_old["requester"] = changes["requester"][0]
        generic_new["requester"] = changes["requester"][1]
    if "description" in changes:
        generic_old["description"] = changes["description"][0]
        generic_new["description"] = changes["description"][1]

    if generic_old:
        ticket_event_service.record_event(
            db,
            ticket_id=ticket.id,
            event_type=TicketEventType.TICKET_UPDATED,
            user_id=user.id,
            old_values=generic_old,
            new_values=generic_new,
        )

    # Aplica as alterações.
    if "client" in changes:
        ticket.client_id = new_client.id
        ticket.client = new_client
    if "requester" in changes:
        ticket.requester = changes["requester"][1]
    if "description" in changes:
        ticket.description = changes["description"][1]
    if "label" in changes:
        ticket.label = changes["label"][1]
    if "assignee" in changes:
        ticket.assignee = new_assignee
        ticket.assignee_id = new_assignee.id if new_assignee else None

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Não foi possível atualizar o atendimento.") from exc

    db.refresh(ticket)
    return ticket


# ---------------------------------------------------------------------------
# Cancelamento
# ---------------------------------------------------------------------------


def cancel_ticket(db: Session, ticket_id: UUID, payload: TicketCancel, user: User) -> Ticket:
    """Cancela um atendimento exigindo justificativa (sem exclusão física)."""
    ticket = _get_ticket_locked(db, ticket_id)
    if ticket.status == TicketStatus.CANCELLED:
        raise ConflictError("Atendimento já cancelado.")

    # A Sprint é travada depois do atendimento (ordem ticket → Sprint) para
    # impedir que um cancelamento concorrente altere uma Sprint já encerrada.
    if ticket.location == TicketLocation.SPRINT and ticket.sprint_id is not None:
        sprint = db.scalar(select(Sprint).where(Sprint.id == ticket.sprint_id).with_for_update())
        if sprint is not None and sprint.status == SprintStatus.CLOSED:
            raise ConflictError("Não é possível cancelar um atendimento de uma Sprint encerrada.")

    previous_status = ticket.status
    previous_location = ticket.location

    ticket.status = TicketStatus.CANCELLED
    ticket.cancelled_at = datetime.now(UTC)
    ticket.cancelled_by_id = user.id
    ticket.cancellation_reason = payload.reason

    ticket_event_service.record_event(
        db,
        ticket_id=ticket.id,
        event_type=TicketEventType.TICKET_CANCELLED,
        user_id=user.id,
        old_values={"status": _value(previous_status)},
        new_values={"status": TicketStatus.CANCELLED.value},
        metadata={
            "reason": payload.reason,
            "previous_status": _value(previous_status),
            "previous_location": _value(previous_location),
        },
    )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Não foi possível cancelar o atendimento.") from exc

    db.refresh(ticket)
    return ticket


# ---------------------------------------------------------------------------
# Listagem, pesquisa e filtros
# ---------------------------------------------------------------------------


def _search_match_ids(term: str) -> Any:
    """IDs de atendimentos que correspondem ao termo, usando índices.

    A busca é dividida em duas ramificações unidas com `UNION`:

    * campos do próprio atendimento (número, solicitante, descrição);
    * campos do cliente (razão social, nome fantasia, CNPJ).

    Isso permite que o PostgreSQL use BitmapOr dos índices trigram em vez de
    varrer a tabela inteira quando a condição envolve um `JOIN` com clientes.
    """
    digits = only_digits(term)

    ticket_matches = select(Ticket.id).where(
        or_(
            _ilike(Ticket.number, term),
            search_like(Ticket.requester, term),
            search_like(Ticket.description_text, term),
        )
    )

    client_conditions = [
        search_like(Client.legal_name, term),
        search_like(Client.trade_name, term),
    ]
    # Só trata o termo como CNPJ quando ele não contém letras (evita que um
    # número de atendimento com prefixo "ATD" vire uma busca de CNPJ).
    if digits and not any(char.isalpha() for char in term):
        client_conditions.append(Client.cnpj.like(f"%{digits}%"))
    client_matches = (
        select(Ticket.id).join(Client, Ticket.client_id == Client.id).where(or_(*client_conditions))
    )
    return ticket_matches.union(client_matches)


def _build_conditions(
    *,
    search: str | None = None,
    number: str | None = None,
    requester: str | None = None,
    client_id: UUID | None = None,
    sprint_id: UUID | None = None,
    label: TicketLabel | None = None,
    assignee_id: UUID | None = None,
    status: TicketStatus | None = None,
    location: TicketLocation | None = None,
    created_from: date | None = None,
    created_to: date | None = None,
    completed_from: date | None = None,
    completed_to: date | None = None,
) -> list[Any]:
    conditions: list[Any] = []

    if search:
        term = normalize_term(search)
        if term:
            conditions.append(Ticket.id.in_(_search_match_ids(term)))

    if number:
        term = normalize_term(number)
        if term:
            conditions.append(_ilike(Ticket.number, term))
    if requester:
        term = normalize_term(requester)
        if term:
            conditions.append(search_like(Ticket.requester, term))
    if client_id is not None:
        conditions.append(Ticket.client_id == client_id)
    if sprint_id is not None:
        conditions.append(Ticket.sprint_id == sprint_id)
    if label is not None:
        conditions.append(Ticket.label == label)
    if assignee_id is not None:
        conditions.append(Ticket.assignee_id == assignee_id)
    if status is not None:
        conditions.append(Ticket.status == status)
    if location is not None:
        conditions.append(Ticket.location == location)
    if created_from is not None:
        conditions.append(Ticket.created_at >= _day_start(created_from))
    if created_to is not None:
        conditions.append(Ticket.created_at < _day_end(created_to))
    if completed_from is not None:
        conditions.append(Ticket.completed_at >= _day_start(completed_from))
    if completed_to is not None:
        conditions.append(Ticket.completed_at < _day_end(completed_to))

    return conditions


def _order_and_paginate(
    db: Session, stmt: Any, *, sort: str, page: int, limit: int
) -> Page[TicketRead]:
    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)

    descending = sort.startswith("-")
    column_name = sort[1:] if descending else sort
    column = SORTABLE_COLUMNS.get(column_name, Ticket.created_at)
    stmt = stmt.order_by(column.desc() if descending else column.asc(), Ticket.id.asc())
    stmt = stmt.offset((page - 1) * limit).limit(limit)

    items = list(db.scalars(stmt).all())
    return paginate(items, total=total, page=page, limit=limit)


def list_tickets(
    db: Session,
    *,
    page: int,
    limit: int,
    search: str | None = None,
    number: str | None = None,
    requester: str | None = None,
    client_id: UUID | None = None,
    sprint_id: UUID | None = None,
    label: TicketLabel | None = None,
    assignee_id: UUID | None = None,
    status: TicketStatus | None = None,
    location: TicketLocation | None = None,
    created_from: date | None = None,
    created_to: date | None = None,
    completed_from: date | None = None,
    completed_to: date | None = None,
    sort: str = "-created_at",
) -> Page[TicketRead]:
    """Pesquisa global de atendimentos (paginada, com filtros combináveis)."""
    conditions = _build_conditions(
        search=search,
        number=number,
        requester=requester,
        client_id=client_id,
        sprint_id=sprint_id,
        label=label,
        assignee_id=assignee_id,
        status=status,
        location=location,
        created_from=created_from,
        created_to=created_to,
        completed_from=completed_from,
        completed_to=completed_to,
    )
    base = select(Ticket).join(Client, Ticket.client_id == Client.id).where(*conditions)
    return _order_and_paginate(db, base, sort=sort, page=page, limit=limit)


def list_backlog(
    db: Session,
    *,
    page: int,
    limit: int,
    search: str | None = None,
    label: TicketLabel | None = None,
    assignee_id: UUID | None = None,
    created_from: date | None = None,
    created_to: date | None = None,
    sort: str = "-created_at",
) -> Page[TicketRead]:
    """Atendimentos ativos do backlog global (independente de sprints)."""
    conditions = _build_conditions(
        search=search,
        label=label,
        assignee_id=assignee_id,
        created_from=created_from,
        created_to=created_to,
    )
    conditions += [
        Ticket.location == TicketLocation.BACKLOG,
        Ticket.status == TicketStatus.BACKLOG,
    ]
    base = select(Ticket).join(Client, Ticket.client_id == Client.id).where(*conditions)
    return _order_and_paginate(db, base, sort=sort, page=page, limit=limit)


def list_client_tickets(
    db: Session,
    client_id: UUID,
    *,
    page: int,
    limit: int,
    search: str | None = None,
    label: TicketLabel | None = None,
    assignee_id: UUID | None = None,
    status: TicketStatus | None = None,
    created_from: date | None = None,
    created_to: date | None = None,
    completed_from: date | None = None,
    completed_to: date | None = None,
    include_cancelled: bool = False,
    sort: str = "-created_at",
) -> Page[TicketRead]:
    """Histórico de atendimentos de um cliente (cancelados sob demanda)."""
    if db.get(Client, client_id) is None:
        raise NotFoundError("Cliente não encontrado.")

    conditions = _build_conditions(
        search=search,
        label=label,
        assignee_id=assignee_id,
        status=status,
        created_from=created_from,
        created_to=created_to,
        completed_from=completed_from,
        completed_to=completed_to,
    )
    conditions.append(Ticket.client_id == client_id)
    if status is None and not include_cancelled:
        conditions.append(Ticket.status != TicketStatus.CANCELLED)

    base = select(Ticket).join(Client, Ticket.client_id == Client.id).where(*conditions)
    return _order_and_paginate(db, base, sort=sort, page=page, limit=limit)


def quick_search(db: Session, *, term: str, limit: int = 8) -> TicketQuickSearchResponse:
    """Pesquisa rápida para o palette global.

    Devolve apenas os campos exibidos no resultado (nunca a descrição JSONB
    completa) e um trecho de texto ao redor do termo. A consulta é única, com
    `JOIN`/`LEFT JOIN` para cliente, responsável e Sprint — sem N+1.
    """
    normalized = normalize_term(term)
    if not normalized:
        return TicketQuickSearchResponse(items=[], total=0)

    conditions = _build_conditions(search=normalized)
    count_stmt = select(func.count()).select_from(Ticket).where(*conditions)
    total = int(db.scalar(count_stmt) or 0)

    prefix_pattern = f"{escape_like(normalized)}%"
    priority = case(
        (func.lower(Ticket.number) == normalized.lower(), 0),
        (Ticket.number.ilike(prefix_pattern, escape="\\"), 1),
        else_=2,
    )

    stmt = (
        select(
            Ticket.id.label("ticket_id"),
            Ticket.number,
            Ticket.requester,
            Ticket.label,
            Ticket.status,
            Ticket.location,
            Ticket.description_text,
            Ticket.created_at,
            Ticket.updated_at,
            Ticket.completed_at,
            Ticket.cancelled_at,
            Client.id.label("client_id"),
            Client.legal_name,
            Client.trade_name,
            Client.cnpj,
            User.id.label("assignee_id"),
            User.name.label("assignee_name"),
            User.email.label("assignee_email"),
            Sprint.id.label("sprint_id"),
            Sprint.name.label("sprint_name"),
            Sprint.status.label("sprint_status"),
        )
        .join(Client, Ticket.client_id == Client.id)
        .outerjoin(User, Ticket.assignee_id == User.id)
        .outerjoin(Sprint, Ticket.sprint_id == Sprint.id)
        .where(*conditions)
        .order_by(priority, Ticket.updated_at.desc(), Ticket.id.asc())
        .limit(limit)
    )

    items: list[TicketSearchItem] = []
    for row in db.execute(stmt).all():
        assignee = None
        if row.assignee_id is not None:
            assignee = UserRef(
                id=row.assignee_id,
                name=row.assignee_name,
                email=row.assignee_email,
            )
        sprint = None
        if row.sprint_id is not None:
            sprint = SprintRef(
                id=row.sprint_id,
                name=row.sprint_name,
                status=row.sprint_status,
            )
        items.append(
            TicketSearchItem(
                id=row.ticket_id,
                number=row.number,
                client=ClientRef(
                    id=row.client_id,
                    legal_name=row.legal_name,
                    trade_name=row.trade_name,
                    cnpj=row.cnpj,
                ),
                requester=row.requester,
                label=row.label,
                status=row.status,
                location=row.location,
                assignee=assignee,
                sprint=sprint,
                description_snippet=build_snippet(row.description_text, normalized),
                created_at=row.created_at,
                updated_at=row.updated_at,
                completed_at=row.completed_at,
                cancelled_at=row.cancelled_at,
            )
        )

    return TicketQuickSearchResponse(items=items, total=total)


def suggest_requesters(db: Session, client_id: UUID, *, query: str | None, limit: int) -> list[str]:
    """Sugestões de solicitantes já usados por aquele cliente (sem cadastro próprio)."""
    if db.get(Client, client_id) is None:
        raise NotFoundError("Cliente não encontrado.")

    stmt = select(func.min(Ticket.requester)).where(Ticket.client_id == client_id)
    if query:
        stmt = stmt.where(search_like(Ticket.requester, query))
    # Deduplicação case-insensitiva e ordem alfabética ignorando maiúsculas.
    stmt = (
        stmt.group_by(func.lower(Ticket.requester))
        .order_by(func.lower(func.min(Ticket.requester)).asc())
        .limit(limit)
    )
    return list(db.scalars(stmt).all())
