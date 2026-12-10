"""Gravação e consulta dos eventos de auditoria (linha do tempo).

`record_event` **não** faz commit: o evento é adicionado à sessão corrente e é
persistido junto com a operação que o originou, garantindo atomicidade
(ou a operação e o evento acontecem, ou nenhum dos dois).

A API não expõe nenhuma operação de edição/exclusão de eventos — o histórico é
imutável pela aplicação.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.ticket import Ticket, TicketEventType
from app.models.ticket_event import TicketEvent
from app.schemas.common import Page, paginate
from app.schemas.ticket_event import TicketEventRead


def record_event(
    db: Session,
    *,
    ticket_id: UUID,
    event_type: TicketEventType,
    user_id: UUID,
    old_values: dict[str, Any] | None = None,
    new_values: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
    source_sprint_id: UUID | None = None,
    target_sprint_id: UUID | None = None,
    old_status: str | None = None,
    new_status: str | None = None,
    old_location: str | None = None,
    new_location: str | None = None,
) -> TicketEvent:
    """Registra um evento na transação corrente (sem commit)."""
    event = TicketEvent(
        ticket_id=ticket_id,
        event_type=event_type.value,
        user_id=user_id,
        old_values=old_values,
        new_values=new_values,
        event_metadata=metadata,
        source_sprint_id=source_sprint_id,
        target_sprint_id=target_sprint_id,
        old_status=old_status,
        new_status=new_status,
        old_location=old_location,
        new_location=new_location,
    )
    db.add(event)
    return event


def list_events(
    db: Session,
    ticket_id: UUID,
    *,
    page: int,
    limit: int,
    order: str = "asc",
) -> Page[TicketEventRead]:
    """Linha do tempo de um atendimento (padrão: ordem cronológica crescente)."""
    if db.get(Ticket, ticket_id) is None:
        raise NotFoundError("Atendimento não encontrado.")

    conditions = [TicketEvent.ticket_id == ticket_id]
    total = int(db.scalar(select(func.count()).select_from(TicketEvent).where(*conditions)) or 0)

    stmt = select(TicketEvent).where(*conditions)
    stmt = stmt.order_by(
        TicketEvent.created_at.desc() if order == "desc" else TicketEvent.created_at.asc()
    )
    stmt = stmt.offset((page - 1) * limit).limit(limit)

    items = list(db.scalars(stmt).all())
    return paginate(items, total=total, page=page, limit=limit)
