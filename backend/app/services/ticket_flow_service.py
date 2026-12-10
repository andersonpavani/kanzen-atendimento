"""Movimentações de atendimentos entre backlog, Sprints e filas do Kanban.

Decisões de concorrência:
* Toda operação que altera um atendimento trava primeiro a linha do próprio
  atendimento (`SELECT ... FOR UPDATE`) e depois, se necessário, as linhas das
  Sprints envolvidas (em ordem de UUID). Essa ordem fixa evita deadlocks.
* Encerramento/exclusão de Sprint trava apenas a linha da Sprint. Como essas
  operações não adquirem locks de atendimento, não há ciclo de espera com as
  movimentações.
* As operações do quadro de uma mesma Sprint são serializadas pelo lock da
  linha da Sprint, o que também protege o cálculo de posições.
"""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, UnprocessableError
from app.models.sprint import Sprint
from app.models.ticket import (
    BOARD_STATUSES,
    Ticket,
    TicketEventType,
    TicketLocation,
    TicketStatus,
)
from app.models.ticket_completion import TicketCompletion
from app.models.user import User
from app.schemas.ticket import (
    TicketComplete,
    TicketMove,
    TicketMoveToSprint,
    TicketReopen,
    TicketTransferSprint,
)
from app.services import notification_service, sprint_service, ticket_event_service

# Distância entre posições consecutivas ao anexar um card ao fim da fila.
POSITION_STEP = 1024.0
# Abaixo deste intervalo, a fila é reindexada (operação rara).
MIN_POSITION_GAP = 1e-6


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------


def _value(value: Any) -> Any:
    return value.value if hasattr(value, "value") else value


def _sprint_name(sprint: Sprint | None) -> str | None:
    return sprint.name if sprint is not None else None


def _snapshot(ticket: Ticket, sprint: Sprint | None = None) -> dict[str, Any]:
    return {
        "sprint_id": str(ticket.sprint_id) if ticket.sprint_id else None,
        "sprint_name": _sprint_name(sprint),
        "status": _value(ticket.status),
        "location": _value(ticket.location),
        "board_position": ticket.board_position,
    }


def _lock_ticket(db: Session, ticket_id: UUID) -> Ticket:
    ticket = db.scalar(select(Ticket).where(Ticket.id == ticket_id).with_for_update())
    if ticket is None:
        raise NotFoundError("Atendimento não encontrado.")
    return ticket


def _lock_sprints(db: Session, sprint_ids: list[UUID]) -> dict[UUID, Sprint]:
    """Trava as Sprints em ordem determinística de UUID."""
    locked: dict[UUID, Sprint] = {}
    for sprint_id in sorted(set(sprint_ids), key=str):
        sprint = db.scalar(select(Sprint).where(Sprint.id == sprint_id).with_for_update())
        if sprint is None:
            raise NotFoundError("Sprint não encontrada.")
        locked[sprint_id] = sprint
    return locked


def _resolve_active_user(db: Session, user_id: UUID) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("Usuário não encontrado.")
    if not user.is_active:
        raise UnprocessableError("Responsável deve ser um usuário ativo.")
    return user


def _user_ref(user: User | None) -> dict[str, Any] | None:
    if user is None:
        return None
    return {"id": str(user.id), "name": user.name}


def _commit(db: Session, message: str) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(message) from exc


def _queue_tickets(
    db: Session,
    *,
    sprint_id: UUID,
    status: TicketStatus,
    exclude_ticket_id: UUID | None,
) -> list[Ticket]:
    stmt = select(Ticket).where(
        Ticket.sprint_id == sprint_id,
        Ticket.status == status,
    )
    if exclude_ticket_id is not None:
        stmt = stmt.where(Ticket.id != exclude_ticket_id)
    stmt = stmt.order_by(
        Ticket.board_position.asc().nulls_last(),
        Ticket.created_at.asc(),
        Ticket.id.asc(),
    )
    return list(db.scalars(stmt).all())


def _position_between(previous: float | None, following: float | None) -> float | None:
    if previous is None and following is None:
        return POSITION_STEP
    if previous is None:
        assert following is not None
        return following / 2 if following > MIN_POSITION_GAP else None
    if following is None:
        return previous + POSITION_STEP
    if following - previous <= MIN_POSITION_GAP:
        return None
    return (previous + following) / 2


def _rebalance(db: Session, tickets: list[Ticket]) -> None:
    for index, ticket in enumerate(tickets, start=1):
        ticket.board_position = POSITION_STEP * index
    db.flush()


def _resolve_position(
    db: Session,
    *,
    sprint_id: UUID,
    status: TicketStatus,
    moving_ticket_id: UUID,
    before_ticket_id: UUID | None,
    after_ticket_id: UUID | None,
) -> float:
    """Calcula a posição persistente, atualizando no máximo a fila afetada.

    Em condições normais apenas o card movimentado recebe nova posição. A fila
    inteira só é reindexada quando o intervalo fracionário se esgota.
    """
    queue = _queue_tickets(
        db, sprint_id=sprint_id, status=status, exclude_ticket_id=moving_ticket_id
    )
    ids = [ticket.id for ticket in queue]

    if before_ticket_id is not None and before_ticket_id not in ids:
        raise UnprocessableError("O card anterior informado não pertence à fila de destino.")
    if after_ticket_id is not None and after_ticket_id not in ids:
        raise UnprocessableError("O card seguinte informado não pertence à fila de destino.")
    if before_ticket_id is not None and before_ticket_id == moving_ticket_id:
        raise UnprocessableError("O card não pode ser vizinho de si mesmo.")
    if after_ticket_id is not None and after_ticket_id == moving_ticket_id:
        raise UnprocessableError("O card não pode ser vizinho de si mesmo.")

    if before_ticket_id is not None and after_ticket_id is not None:
        before_index = ids.index(before_ticket_id)
        after_index = ids.index(after_ticket_id)
        if after_index != before_index + 1:
            raise UnprocessableError("Os cards vizinhos informados não são adjacentes.")
        index = after_index
    elif before_ticket_id is not None:
        index = ids.index(before_ticket_id) + 1
    elif after_ticket_id is not None:
        index = ids.index(after_ticket_id)
    else:
        index = len(queue)

    previous = queue[index - 1].board_position if index > 0 else None
    following = queue[index].board_position if index < len(queue) else None
    position = _position_between(previous, following)
    if position is not None:
        return position

    # Intervalo esgotado: reindexa somente esta fila.
    _rebalance(db, queue)
    previous = queue[index - 1].board_position if index > 0 else None
    following = queue[index].board_position if index < len(queue) else None
    position = _position_between(previous, following)
    if position is None:  # pragma: no cover - proteção após rebalanceamento
        raise ConflictError("Não foi possível calcular a posição do card.")
    return position


def _append_position(db: Session, *, sprint_id: UUID, status: TicketStatus) -> float:
    return _resolve_position(
        db,
        sprint_id=sprint_id,
        status=status,
        moving_ticket_id=UUID(int=0),
        before_ticket_id=None,
        after_ticket_id=None,
    )


def _event(
    db: Session,
    *,
    ticket: Ticket,
    event_type: TicketEventType,
    user: User,
    old_values: dict[str, Any] | None,
    new_values: dict[str, Any] | None,
    source_sprint_id: UUID | None = None,
    target_sprint_id: UUID | None = None,
    old_status: str | None = None,
    new_status: str | None = None,
    old_location: str | None = None,
    new_location: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    ticket_event_service.record_event(
        db,
        ticket_id=ticket.id,
        event_type=event_type,
        user_id=user.id,
        old_values=old_values,
        new_values=new_values,
        metadata=metadata,
        source_sprint_id=source_sprint_id,
        target_sprint_id=target_sprint_id,
        old_status=old_status,
        new_status=new_status,
        old_location=old_location,
        new_location=new_location,
    )


def _apply_assignee(db: Session, ticket: Ticket, assignee_id: UUID, user: User) -> bool:
    """Atribui/atualiza o responsável na transação corrente."""
    if ticket.assignee_id == assignee_id:
        return False
    assignee = _resolve_active_user(db, assignee_id)
    old_assignee = ticket.assignee
    ticket.assignee = assignee
    ticket.assignee_id = assignee.id
    _event(
        db,
        ticket=ticket,
        event_type=TicketEventType.TICKET_ASSIGNEE_CHANGED,
        user=user,
        old_values={"assignee": _user_ref(old_assignee)},
        new_values={"assignee": _user_ref(assignee)},
    )
    notification_service.notify_assignment(
        db,
        ticket,
        old_assignee_id=old_assignee.id if old_assignee else None,
        new_assignee_id=assignee.id,
        actor_id=user.id,
    )
    return True


def _next_cycle_number(db: Session, ticket_id: UUID) -> int:
    current = db.scalar(
        select(func.max(TicketCompletion.cycle_number)).where(
            TicketCompletion.ticket_id == ticket_id
        )
    )
    return int(current or 0) + 1


# ---------------------------------------------------------------------------
# Backlog ⇄ Sprint
# ---------------------------------------------------------------------------


def move_to_sprint(
    db: Session,
    ticket_id: UUID,
    payload: TicketMoveToSprint,
    user: User,
) -> Ticket:
    """Backlog → Sprint aberta (o atendimento inicia em TODO)."""
    ticket = _lock_ticket(db, ticket_id)
    if ticket.status == TicketStatus.CANCELLED:
        raise ConflictError("Atendimentos cancelados não podem ser movidos para uma Sprint.")
    if ticket.location == TicketLocation.SPRINT or ticket.sprint_id is not None:
        raise ConflictError(
            "O atendimento já pertence a uma Sprint. Use a transferência entre Sprints."
        )
    if ticket.status != TicketStatus.BACKLOG:
        raise ConflictError("Somente atendimentos do backlog podem entrar em uma Sprint.")

    sprint = _lock_sprints(db, [payload.sprint_id])[payload.sprint_id]
    sprint_service.require_open(sprint, action="mover atendimentos")

    old = _snapshot(ticket)
    ticket.sprint_id = sprint.id
    ticket.location = TicketLocation.SPRINT
    ticket.status = TicketStatus.TODO
    ticket.board_position = _append_position(db, sprint_id=sprint.id, status=TicketStatus.TODO)
    new = _snapshot(ticket, sprint)

    _event(
        db,
        ticket=ticket,
        event_type=TicketEventType.TICKET_ADDED_TO_SPRINT,
        user=user,
        old_values=old,
        new_values=new,
        target_sprint_id=sprint.id,
        old_status=TicketStatus.BACKLOG.value,
        new_status=TicketStatus.TODO.value,
        old_location=TicketLocation.BACKLOG.value,
        new_location=TicketLocation.SPRINT.value,
        metadata={"sprint_id": str(sprint.id), "sprint_name": sprint.name},
    )
    _commit(db, "Não foi possível mover o atendimento para a Sprint.")
    db.refresh(ticket)
    return ticket


def move_to_backlog(db: Session, ticket_id: UUID, user: User) -> Ticket:
    """Sprint → backlog global (preserva responsável e dados).

    Atendimentos cancelados também precisam sair da Sprint antes do
    encerramento; nesse caso a situação CANCELLED é preservada e o atendimento
    não volta a aparecer como ativo no backlog.
    """
    ticket = _lock_ticket(db, ticket_id)
    if ticket.location != TicketLocation.SPRINT or ticket.sprint_id is None:
        raise ConflictError("O atendimento não está em uma Sprint.")
    if ticket.status == TicketStatus.COMPLETED:
        raise ConflictError(
            "Atendimento concluído não pode voltar diretamente ao backlog. Use a reabertura."
        )

    source = _lock_sprints(db, [ticket.sprint_id])[ticket.sprint_id]
    sprint_service.require_open(source, action="mover atendimentos")

    old = _snapshot(ticket, source)
    preserved_cancelled = ticket.status == TicketStatus.CANCELLED
    ticket.sprint_id = None
    ticket.location = TicketLocation.BACKLOG
    ticket.board_position = None
    ticket.status = TicketStatus.CANCELLED if preserved_cancelled else TicketStatus.BACKLOG
    new = _snapshot(ticket)

    _event(
        db,
        ticket=ticket,
        event_type=TicketEventType.TICKET_REMOVED_FROM_SPRINT,
        user=user,
        old_values=old,
        new_values=new,
        source_sprint_id=source.id,
        old_status=_value(old["status"]),
        new_status=_value(ticket.status),
        old_location=TicketLocation.SPRINT.value,
        new_location=TicketLocation.BACKLOG.value,
        metadata={
            "sprint_id": str(source.id),
            "sprint_name": source.name,
            "preserved_cancelled": preserved_cancelled,
        },
    )
    _commit(db, "Não foi possível retornar o atendimento ao backlog.")
    db.refresh(ticket)
    return ticket


def transfer_sprint(
    db: Session,
    ticket_id: UUID,
    payload: TicketTransferSprint,
    user: User,
) -> Ticket:
    """Sprint aberta → outra Sprint aberta (recomeça em TODO)."""
    ticket = _lock_ticket(db, ticket_id)
    if ticket.status == TicketStatus.CANCELLED:
        raise ConflictError("Atendimentos cancelados não podem ser transferidos entre Sprints.")
    if ticket.status == TicketStatus.COMPLETED:
        raise ConflictError("Atendimento concluído deve ser reaberto antes de ser transferido.")
    if ticket.location != TicketLocation.SPRINT or ticket.sprint_id is None:
        raise ConflictError("O atendimento não está em uma Sprint.")
    if payload.target_sprint_id == ticket.sprint_id:
        raise ConflictError("A Sprint de destino deve ser diferente da Sprint atual.")

    sprints = _lock_sprints(db, [ticket.sprint_id, payload.target_sprint_id])
    source = sprints[ticket.sprint_id]
    target = sprints[payload.target_sprint_id]
    sprint_service.require_open(source, action="mover atendimentos")
    sprint_service.require_open(target, action="mover atendimentos")

    old = _snapshot(ticket, source)
    ticket.sprint_id = target.id
    ticket.status = TicketStatus.TODO
    ticket.location = TicketLocation.SPRINT
    ticket.board_position = _append_position(db, sprint_id=target.id, status=TicketStatus.TODO)
    new = _snapshot(ticket, target)

    _event(
        db,
        ticket=ticket,
        event_type=TicketEventType.TICKET_TRANSFERRED_BETWEEN_SPRINTS,
        user=user,
        old_values=old,
        new_values=new,
        source_sprint_id=source.id,
        target_sprint_id=target.id,
        old_status=_value(old["status"]),
        new_status=TicketStatus.TODO.value,
        old_location=TicketLocation.SPRINT.value,
        new_location=TicketLocation.SPRINT.value,
        metadata={
            "source_sprint_id": str(source.id),
            "source_sprint_name": source.name,
            "target_sprint_id": str(target.id),
            "target_sprint_name": target.name,
        },
    )
    _commit(db, "Não foi possível transferir o atendimento entre Sprints.")
    db.refresh(ticket)
    return ticket


# ---------------------------------------------------------------------------
# Kanban
# ---------------------------------------------------------------------------


def move_ticket(
    db: Session,
    ticket_id: UUID,
    payload: TicketMove,
    user: User,
    *,
    explicit_completion: bool = False,
) -> Ticket:
    """Move/reordena um card dentro da Sprint, aplicando as regras de negócio."""
    ticket = _lock_ticket(db, ticket_id)
    if ticket.status == TicketStatus.CANCELLED:
        raise ConflictError("Atendimentos cancelados não participam do fluxo do Kanban.")
    if ticket.location != TicketLocation.SPRINT or ticket.sprint_id is None:
        raise ConflictError("O atendimento não está em uma Sprint.")

    sprint = _lock_sprints(db, [ticket.sprint_id])[ticket.sprint_id]
    sprint_service.require_open(sprint, action="movimentar cards")

    target_status = payload.target_status
    if target_status not in BOARD_STATUSES:
        raise UnprocessableError("A fila de destino deve ser uma fila operacional do Kanban.")

    old_status = ticket.status
    if old_status == TicketStatus.COMPLETED:
        if explicit_completion:
            raise ConflictError("O atendimento já está concluído.")
        if target_status != TicketStatus.COMPLETED:
            raise ConflictError(
                "Atendimento concluído não pode ser movido entre filas. Use a reabertura."
            )

    assignment_changed = False
    if target_status == TicketStatus.IN_PROGRESS:
        if ticket.assignee_id is None and payload.assignee_id is None:
            raise UnprocessableError(
                "É obrigatório definir um responsável para mover o atendimento "
                "para Em desenvolvimento."
            )
        if payload.assignee_id is not None:
            assignment_changed = _apply_assignee(db, ticket, payload.assignee_id, user)
        elif ticket.assignee_id is None:  # pragma: no cover - validação acima
            raise UnprocessableError("É obrigatório definir um responsável.")
    elif payload.assignee_id is not None:
        # O modal de responsável é o único cliente previsto para enviar
        # `assignee_id`; ainda assim, validamos e auditamos a atribuição.
        assignment_changed = _apply_assignee(db, ticket, payload.assignee_id, user)

    same_status = old_status == target_status
    wants_reposition = payload.before_ticket_id is not None or payload.after_ticket_id is not None
    if same_status and not wants_reposition:
        # Chamada sem efeito de posição/fila; ainda assim, uma atribuição
        # enviada na mesma operação precisa ser persistida e auditada.
        if assignment_changed:
            _commit(db, "Não foi possível atribuir o responsável.")
            db.refresh(ticket)
        return ticket

    old_position = ticket.board_position
    new_position = _resolve_position(
        db,
        sprint_id=sprint.id,
        status=target_status,
        moving_ticket_id=ticket.id,
        before_ticket_id=payload.before_ticket_id,
        after_ticket_id=payload.after_ticket_id,
    )

    old = _snapshot(ticket, sprint)
    ticket.status = target_status
    ticket.board_position = new_position

    if target_status == TicketStatus.COMPLETED and not same_status:
        now = datetime.now(UTC)
        ticket.completed_at = now
        ticket.completed_by_id = user.id
        db.add(
            TicketCompletion(
                ticket_id=ticket.id,
                sprint_id=sprint.id,
                cycle_number=_next_cycle_number(db, ticket.id),
                completed_at=now,
                completed_by_id=user.id,
            )
        )
        new = _snapshot(ticket, sprint)
        _event(
            db,
            ticket=ticket,
            event_type=TicketEventType.TICKET_COMPLETED,
            user=user,
            old_values=old,
            new_values=new,
            source_sprint_id=sprint.id,
            target_sprint_id=sprint.id,
            old_status=_value(old_status),
            new_status=TicketStatus.COMPLETED.value,
            old_location=TicketLocation.SPRINT.value,
            new_location=TicketLocation.SPRINT.value,
            metadata={
                "sprint_name": sprint.name,
                "completed_at": now.isoformat(),
                "completed_by": _user_ref(user),
            },
        )
    else:
        new = _snapshot(ticket, sprint)
        event_type = (
            TicketEventType.TICKET_MOVED
            if not same_status
            else TicketEventType.TICKET_POSITION_CHANGED
        )
        _event(
            db,
            ticket=ticket,
            event_type=event_type,
            user=user,
            old_values={**old, "board_position": old_position},
            new_values={**new, "board_position": new_position},
            source_sprint_id=sprint.id,
            target_sprint_id=sprint.id,
            old_status=_value(old_status),
            new_status=_value(target_status),
            old_location=TicketLocation.SPRINT.value,
            new_location=TicketLocation.SPRINT.value,
            metadata={"sprint_name": sprint.name},
        )

    _commit(db, "Não foi possível movimentar o atendimento.")
    db.refresh(ticket)
    return ticket


def complete_ticket(
    db: Session,
    ticket_id: UUID,
    payload: TicketComplete,
    user: User,
) -> Ticket:
    """Conclusão explícita (a data/usuário são definidos pelo backend)."""
    return move_ticket(
        db,
        ticket_id,
        TicketMove(
            target_status=TicketStatus.COMPLETED,
            before_ticket_id=payload.before_ticket_id,
            after_ticket_id=payload.after_ticket_id,
        ),
        user,
        explicit_completion=True,
    )


def reopen_ticket(
    db: Session,
    ticket_id: UUID,
    payload: TicketReopen,
    user: User,
) -> Ticket:
    """Reabre um atendimento concluído para o backlog ou para TODO de uma Sprint."""
    ticket = _lock_ticket(db, ticket_id)
    if ticket.status != TicketStatus.COMPLETED:
        raise ConflictError("Somente atendimentos concluídos podem ser reabertos.")

    old = _snapshot(ticket, ticket.sprint)
    old_sprint_id = ticket.sprint_id
    old_completed_at = ticket.completed_at
    old_completed_by_id = ticket.completed_by_id

    target_sprint: Sprint | None = None
    if payload.target == "SPRINT":
        assert payload.sprint_id is not None
        target_sprint = _lock_sprints(db, [payload.sprint_id])[payload.sprint_id]
        sprint_service.require_open(target_sprint, action="reabrir atendimentos")

    now = datetime.now(UTC)
    latest = db.scalar(
        select(TicketCompletion)
        .where(
            TicketCompletion.ticket_id == ticket.id,
            TicketCompletion.reopened_at.is_(None),
        )
        .order_by(TicketCompletion.cycle_number.desc())
        .with_for_update()
    )
    if latest is None and old_completed_at is not None and old_completed_by_id is not None:
        # Compatibilidade com conclusões anteriores à criação do histórico.
        latest = TicketCompletion(
            ticket_id=ticket.id,
            sprint_id=ticket.sprint_id,
            cycle_number=_next_cycle_number(db, ticket.id),
            completed_at=old_completed_at,
            completed_by_id=old_completed_by_id,
        )
        db.add(latest)
        db.flush()

    if latest is not None:
        latest.reopened_at = now
        latest.reopened_by_id = user.id
        latest.reopen_target_location = (
            TicketLocation.SPRINT.value
            if target_sprint is not None
            else TicketLocation.BACKLOG.value
        )
        latest.reopen_target_sprint_id = target_sprint.id if target_sprint else None

    ticket.completed_at = None
    ticket.completed_by_id = None
    if target_sprint is None:
        ticket.sprint_id = None
        ticket.location = TicketLocation.BACKLOG
        ticket.status = TicketStatus.BACKLOG
        ticket.board_position = None
    else:
        ticket.sprint_id = target_sprint.id
        ticket.location = TicketLocation.SPRINT
        ticket.status = TicketStatus.TODO
        ticket.board_position = _append_position(
            db, sprint_id=target_sprint.id, status=TicketStatus.TODO
        )

    new = _snapshot(ticket, target_sprint)
    _event(
        db,
        ticket=ticket,
        event_type=TicketEventType.TICKET_REOPENED,
        user=user,
        old_values=old,
        new_values=new,
        source_sprint_id=old_sprint_id,
        target_sprint_id=target_sprint.id if target_sprint else None,
        old_status=TicketStatus.COMPLETED.value,
        new_status=_value(ticket.status),
        old_location=TicketLocation.SPRINT.value,
        new_location=_value(ticket.location),
        metadata={
            "reopened_at": now.isoformat(),
            "reopened_by": _user_ref(user),
            "target": "SPRINT" if target_sprint else "BACKLOG",
            "target_sprint_id": str(target_sprint.id) if target_sprint else None,
            "target_sprint_name": target_sprint.name if target_sprint else None,
        },
    )
    _commit(db, "Não foi possível reabrir o atendimento.")
    db.refresh(ticket)
    return ticket
