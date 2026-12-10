"""Entidade TicketEvent — linha do tempo/auditoria dos atendimentos.

Histórico **imutável**: a aplicação não expõe nenhum endpoint de edição ou
exclusão destes registros. Os eventos são gravados na mesma transação da
operação que os originou (ver `app.services.ticket_event_service`).
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.db.base import Base
from app.models.ticket import ticket_event_type


class TicketEvent(Base):
    __tablename__ = "ticket_events"
    __table_args__ = (
        Index("ix_tickets_events_ticket_created", "ticket_id", "created_at"),
        Index("ix_tickets_events_user_id", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    ticket_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(ticket_event_type, nullable=False)

    # Origem/destino e estados (colunas explícitas para consultas/auditoria,
    # além dos JSONs de valores antigos e novos).
    source_sprint_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("sprints.id", ondelete="SET NULL"), nullable=True
    )
    target_sprint_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("sprints.id", ondelete="SET NULL"), nullable=True
    )
    old_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    new_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    old_location: Mapped[str | None] = mapped_column(String(20), nullable=True)
    new_location: Mapped[str | None] = mapped_column(String(20), nullable=True)

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        # `clock_timestamp()` (e não `now()`) para que vários eventos gravados na
        # mesma transação recebam instantes distintos e a linha do tempo
        # permaneça cronológica.
        DateTime(timezone=True),
        nullable=False,
        server_default=func.clock_timestamp(),
    )
    old_values: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    new_values: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    # `metadata` é reservado pelo SQLAlchemy; o nome da coluna no banco é
    # `metadata` (conforme especificação) e o atributo Python é `event_metadata`.
    event_metadata: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSONB, nullable=True)

    user = relationship("User", lazy="selectin")
    source_sprint = relationship("Sprint", foreign_keys=[source_sprint_id], lazy="selectin")
    target_sprint = relationship("Sprint", foreign_keys=[target_sprint_id], lazy="selectin")

    def __repr__(self) -> str:
        return f"<TicketEvent {self.event_type} ticket={self.ticket_id}>"
