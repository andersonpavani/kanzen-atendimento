"""Schemas da linha do tempo (eventos de auditoria)."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.ticket import TicketEventType
from app.schemas.refs import SprintRef, UserRef


class TicketEventRead(BaseModel):
    """Evento de auditoria — somente leitura (sem endpoints de alteração).

    O atributo Python é `event_metadata` (nome reservado pelo SQLAlchemy na
    entidade) e a chave pública na API é `metadata`, conforme especificação.
    """

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ticket_id: UUID
    event_type: TicketEventType
    user: UserRef
    created_at: datetime
    source_sprint: SprintRef | None
    target_sprint: SprintRef | None
    old_status: str | None
    new_status: str | None
    old_location: str | None
    new_location: str | None
    old_values: dict[str, Any] | None
    new_values: dict[str, Any] | None
    event_metadata: dict[str, Any] | None = Field(default=None, serialization_alias="metadata")
