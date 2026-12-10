"""Entidade Sprint e tipos de auditoria de Sprint.

Uma Sprint é um agrupamento temporário de atendimentos com um quadro Kanban
próprio. Podem existir várias Sprints abertas simultaneamente; uma Sprint
encerrada permanece disponível apenas para consulta e não aceita novas
movimentações operacionais.

A auditoria de Sprint é gravada em `sprint_events` (tabela separada de
`ticket_events`), pois nem toda operação de Sprint possui um atendimento
associado.
"""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.db.base import Base


class SprintStatus(StrEnum):
    """Situação da Sprint."""

    OPEN = "OPEN"
    CLOSED = "CLOSED"


class SprintEventType(StrEnum):
    """Eventos de auditoria das operações de Sprint."""

    SPRINT_CREATED = "SPRINT_CREATED"
    SPRINT_UPDATED = "SPRINT_UPDATED"
    SPRINT_CLOSED = "SPRINT_CLOSED"
    SPRINT_DELETED = "SPRINT_DELETED"


sprint_status_type = Enum(
    *[member.value for member in SprintStatus],
    name="sprint_status",
    native_enum=False,
    length=20,
)
sprint_event_type = Enum(
    *[member.value for member in SprintEventType],
    name="sprint_event_type",
    native_enum=False,
    length=50,
)


class Sprint(Base):
    """Sprint (agrupamento temporário de atendimentos)."""

    __tablename__ = "sprints"
    __table_args__ = (
        CheckConstraint("status IN ('OPEN', 'CLOSED')", name="status_valid"),
        Index("ix_sprints_status", "status"),
        Index("ix_sprints_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[SprintStatus] = mapped_column(
        sprint_status_type, nullable=False, default=SprintStatus.OPEN
    )

    created_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )

    created_by = relationship("User", foreign_keys=[created_by_id], lazy="selectin")
    closed_by = relationship("User", foreign_keys=[closed_by_id], lazy="selectin")
    tickets = relationship("Ticket", back_populates="sprint", foreign_keys="Ticket.sprint_id")

    @property
    def is_open(self) -> bool:
        return self.status == SprintStatus.OPEN

    def __repr__(self) -> str:
        return f"<Sprint {self.name} ({self.status})>"
