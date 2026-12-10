"""Gravação e consulta da auditoria de Sprints (histórico imutável)."""

from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.sprint import Sprint, SprintEventType
from app.models.sprint_event import SprintEvent
from app.schemas.common import Page, paginate
from app.schemas.sprint import SprintEventRead


def record_event(
    db: Session,
    *,
    sprint_id: UUID | None,
    event_type: SprintEventType,
    user_id: UUID,
    old_values: dict[str, Any] | None = None,
    new_values: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> SprintEvent:
    """Registra um evento de Sprint na transação corrente (sem commit)."""
    event = SprintEvent(
        sprint_id=sprint_id,
        event_type=event_type.value,
        user_id=user_id,
        old_values=old_values,
        new_values=new_values,
        event_metadata=metadata,
    )
    db.add(event)
    return event


def list_events(
    db: Session,
    sprint_id: UUID,
    *,
    page: int,
    limit: int,
    order: str = "asc",
) -> Page[SprintEventRead]:
    """Auditoria de uma Sprint (somente leitura, paginada)."""
    from app.core.exceptions import NotFoundError

    if db.get(Sprint, sprint_id) is None:
        raise NotFoundError("Sprint não encontrada.")

    conditions = [SprintEvent.sprint_id == sprint_id]
    total = int(db.scalar(select(func.count()).select_from(SprintEvent).where(*conditions)) or 0)
    stmt = select(SprintEvent).where(*conditions)
    stmt = stmt.order_by(
        SprintEvent.created_at.desc() if order == "desc" else SprintEvent.created_at.asc()
    )
    stmt = stmt.offset((page - 1) * limit).limit(limit)
    return paginate(list(db.scalars(stmt).all()), total=total, page=page, limit=limit)
