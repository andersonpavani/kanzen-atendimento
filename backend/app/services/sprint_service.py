"""Regras de negócio de Sprints e do quadro Kanban (Fase 3)."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.sprint import Sprint, SprintEventType, SprintStatus
from app.models.ticket import BOARD_STATUSES, Ticket, TicketStatus
from app.models.user import User
from app.schemas.common import Page, paginate
from app.schemas.refs import SprintRef, UserRef
from app.schemas.sprint import BoardColumn, SprintBoard, SprintCreate, SprintRead, SprintUpdate
from app.schemas.ticket import TicketRead
from app.services import sprint_event_service

# Nomes apresentados das filas fixas (nesta ordem).
BOARD_COLUMN_NAMES: dict[TicketStatus, str] = {
    TicketStatus.TODO: "A fazer",
    TicketStatus.IN_PROGRESS: "Em desenvolvimento",
    TicketStatus.BLOCKED: "Impedidos",
    TicketStatus.HOMOLOGATION: "Em homologação",
    TicketStatus.COMPLETED: "Concluídos",
}

SORTABLE_COLUMNS = {
    "name": Sprint.name,
    "status": Sprint.status,
    "created_at": Sprint.created_at,
    "closed_at": Sprint.closed_at,
}


def get_sprint(db: Session, sprint_id: UUID) -> Sprint:
    sprint = db.get(Sprint, sprint_id)
    if sprint is None:
        raise NotFoundError("Sprint não encontrada.")
    return sprint


def lock_sprint(db: Session, sprint_id: UUID) -> Sprint:
    """Trava a Sprint (`SELECT ... FOR UPDATE`) para operações transacionais.

    O bloqueio da linha da Sprint serializa encerramento, exclusão e
    movimentações do quadro, evitando que um card entre em uma Sprint que está
    sendo encerrada ou que duas reordenações concorrentes se percam.
    """
    sprint = db.scalar(select(Sprint).where(Sprint.id == sprint_id).with_for_update())
    if sprint is None:
        raise NotFoundError("Sprint não encontrada.")
    return sprint


def require_open(sprint: Sprint, *, action: str = "movimentar atendimentos") -> Sprint:
    if sprint.status != SprintStatus.OPEN:
        raise ConflictError(f"Não é possível {action} em uma Sprint encerrada.")
    return sprint


def _sprint_ref(sprint: Sprint) -> SprintRef:
    return SprintRef(id=sprint.id, name=sprint.name, status=sprint.status)


def _user_ref(user: User) -> UserRef:
    return UserRef(id=user.id, name=user.name, email=user.email)


def _counts(db: Session, sprint_ids: list[UUID]) -> dict[UUID, tuple[int, int]]:
    if not sprint_ids:
        return {}
    total = func.count(Ticket.id)
    completed = func.count(Ticket.id).filter(Ticket.status == TicketStatus.COMPLETED)
    rows = db.execute(
        select(Ticket.sprint_id, total, completed)
        .where(Ticket.sprint_id.in_(sprint_ids))
        .group_by(Ticket.sprint_id)
    ).all()
    return {row[0]: (int(row[1]), int(row[2])) for row in rows}


def _to_read(sprint: Sprint, counts: tuple[int, int] | None = None) -> SprintRead:
    total, completed = counts or (0, 0)
    return SprintRead(
        id=sprint.id,
        name=sprint.name,
        description=sprint.description,
        status=sprint.status,
        created_by=_user_ref(sprint.created_by),
        created_at=sprint.created_at,
        updated_at=sprint.updated_at,
        closed_at=sprint.closed_at,
        closed_by=_user_ref(sprint.closed_by) if sprint.closed_by else None,
        tickets_count=total,
        completed_tickets_count=completed,
    )


def create_sprint(db: Session, payload: SprintCreate, user: User) -> SprintRead:
    sprint = Sprint(
        name=payload.name,
        description=payload.description,
        status=SprintStatus.OPEN,
        created_by_id=user.id,
    )
    db.add(sprint)
    try:
        db.flush()
        sprint_event_service.record_event(
            db,
            sprint_id=sprint.id,
            event_type=SprintEventType.SPRINT_CREATED,
            user_id=user.id,
            new_values={
                "name": sprint.name,
                "description": sprint.description,
                "status": SprintStatus.OPEN.value,
            },
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Não foi possível criar a Sprint.") from exc

    db.refresh(sprint)
    return _to_read(sprint)


def update_sprint(db: Session, sprint_id: UUID, payload: SprintUpdate, user: User) -> SprintRead:
    sprint = lock_sprint(db, sprint_id)
    require_open(sprint, action="editar uma Sprint encerrada")

    old_values: dict[str, Any] = {}
    new_values: dict[str, Any] = {}
    if payload.name != sprint.name:
        old_values["name"] = sprint.name
        new_values["name"] = payload.name
    if payload.description != sprint.description:
        old_values["description"] = sprint.description
        new_values["description"] = payload.description

    if not new_values:
        return _to_read(sprint, _counts(db, [sprint.id]).get(sprint.id))

    sprint.name = payload.name
    sprint.description = payload.description

    sprint_event_service.record_event(
        db,
        sprint_id=sprint.id,
        event_type=SprintEventType.SPRINT_UPDATED,
        user_id=user.id,
        old_values=old_values,
        new_values=new_values,
    )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Não foi possível atualizar a Sprint.") from exc

    db.refresh(sprint)
    return _to_read(sprint, _counts(db, [sprint.id]).get(sprint.id))


def list_sprints(
    db: Session,
    *,
    page: int,
    limit: int,
    status: SprintStatus | None = None,
    search: str | None = None,
    sort: str = "-created_at",
) -> Page[SprintRead]:
    conditions: list[Any] = []
    if status is not None:
        conditions.append(Sprint.status == status)
    if search:
        escaped = search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        conditions.append(
            Sprint.name.ilike(f"%{escaped}%", escape="\\")
            | Sprint.description.ilike(f"%{escaped}%", escape="\\")
        )

    descending = sort.startswith("-")
    column_name = sort[1:] if descending else sort
    column = SORTABLE_COLUMNS.get(column_name, Sprint.created_at)

    total = int(db.scalar(select(func.count()).select_from(Sprint).where(*conditions)) or 0)
    stmt = (
        select(Sprint)
        .where(*conditions)
        .order_by(column.desc() if descending else column.asc(), Sprint.id.asc())
        .offset((page - 1) * limit)
        .limit(limit)
    )
    sprints = list(db.scalars(stmt).all())
    counts = _counts(db, [sprint.id for sprint in sprints])
    items = [_to_read(sprint, counts.get(sprint.id)) for sprint in sprints]
    return paginate(items, total=total, page=page, limit=limit)


def get_sprint_read(db: Session, sprint_id: UUID) -> SprintRead:
    sprint = get_sprint(db, sprint_id)
    return _to_read(sprint, _counts(db, [sprint_id]).get(sprint_id))


def close_sprint(db: Session, sprint_id: UUID, user: User) -> SprintRead:
    """Encerra uma Sprint sem transferências automáticas."""
    sprint = lock_sprint(db, sprint_id)
    if sprint.status != SprintStatus.OPEN:
        raise ConflictError("A Sprint já está encerrada.")

    pending = list(
        db.scalars(
            select(Ticket)
            .where(
                Ticket.sprint_id == sprint.id,
                Ticket.status != TicketStatus.COMPLETED,
            )
            .order_by(Ticket.number.asc())
        ).all()
    )
    if pending:
        from app.core.exceptions import ConflictError as _Conflict

        raise _Conflict(
            "A Sprint não pode ser encerrada enquanto houver atendimentos não "
            "concluídos. Transfira-os para o backlog ou para outra Sprint aberta.",
            extra={
                "pending_tickets": [
                    {
                        "id": str(ticket.id),
                        "number": ticket.number,
                        "status": ticket.status.value
                        if hasattr(ticket.status, "value")
                        else ticket.status,
                    }
                    for ticket in pending
                ]
            },
        )

    sprint.status = SprintStatus.CLOSED
    sprint.closed_at = datetime.now(UTC)
    sprint.closed_by_id = user.id

    counts = _counts(db, [sprint.id]).get(sprint.id, (0, 0))
    sprint_event_service.record_event(
        db,
        sprint_id=sprint.id,
        event_type=SprintEventType.SPRINT_CLOSED,
        user_id=user.id,
        old_values={"status": SprintStatus.OPEN.value},
        new_values={"status": SprintStatus.CLOSED.value},
        metadata={
            "closed_at": sprint.closed_at.isoformat(),
            "tickets_count": counts[0],
            "completed_tickets_count": counts[1],
        },
    )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Não foi possível encerrar a Sprint.") from exc

    db.refresh(sprint)
    return _to_read(sprint, _counts(db, [sprint.id]).get(sprint.id))


def delete_sprint(db: Session, sprint_id: UUID, user: User) -> None:
    sprint = lock_sprint(db, sprint_id)
    associated = int(
        db.scalar(select(func.count()).select_from(Ticket).where(Ticket.sprint_id == sprint.id))
        or 0
    )
    if associated:
        raise ConflictError(
            "A Sprint só pode ser excluída quando não possuir atendimentos associados. "
            "Transfira os atendimentos antes de excluí-la."
        )

    snapshot = {
        "sprint_id": str(sprint.id),
        "name": sprint.name,
        "description": sprint.description,
        "status": sprint.status.value if hasattr(sprint.status, "value") else sprint.status,
    }
    sprint_event_service.record_event(
        db,
        # Sem vínculo com a linha removida: o snapshot preserva a auditoria.
        sprint_id=None,
        event_type=SprintEventType.SPRINT_DELETED,
        user_id=user.id,
        old_values=snapshot,
        metadata=snapshot,
    )
    db.delete(sprint)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Não foi possível excluir a Sprint.") from exc


def get_board(db: Session, sprint_id: UUID) -> SprintBoard:
    """Quadro Kanban organizado nas cinco filas fixas (ordem persistente)."""
    sprint = get_sprint(db, sprint_id)
    tickets = list(
        db.scalars(
            select(Ticket)
            .where(Ticket.sprint_id == sprint.id)
            .order_by(
                Ticket.status.asc(),
                Ticket.board_position.asc().nulls_last(),
                Ticket.created_at.asc(),
                Ticket.id.asc(),
            )
        ).all()
    )

    by_status: dict[TicketStatus, list[Ticket]] = {status: [] for status in BOARD_STATUSES}
    pending: list[Ticket] = []
    for ticket in tickets:
        if ticket.status in by_status:
            by_status[ticket.status].append(ticket)
        if ticket.status != TicketStatus.COMPLETED:
            pending.append(ticket)

    columns = [
        BoardColumn(
            status=status,
            name=BOARD_COLUMN_NAMES[status],
            tickets=[TicketRead.model_validate(ticket) for ticket in by_status[status]],
        )
        for status in BOARD_STATUSES
    ]

    counts = _counts(db, [sprint.id]).get(sprint.id, (0, 0))
    return SprintBoard(
        sprint=_to_read(sprint, counts),
        columns=columns,
        pending_tickets=[TicketRead.model_validate(ticket) for ticket in pending],
    )
