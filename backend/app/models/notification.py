"""Entidade Notification — notificações internas persistentes (Fase 4).

A persistência no PostgreSQL é a fonte oficial. O WebSocket é apenas o canal
de entrega em tempo real; se o usuário estiver desconectado a notificação
continua disponível para sincronização posterior.
"""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import DateTime, Enum, ForeignKey, Index, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.db.base import Base


class NotificationType(StrEnum):
    TICKET_ASSIGNED = "TICKET_ASSIGNED"
    TICKET_NEW_COMMENT = "TICKET_NEW_COMMENT"


notification_type = Enum(
    *[member.value for member in NotificationType],
    name="notification_type",
    native_enum=False,
    length=50,
)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_read_created", "user_id", "read_at", "created_at"),
        Index("ix_notifications_user_created", "user_id", "created_at"),
        Index("ix_notifications_ticket_id", "ticket_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    ticket_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("tickets.id", ondelete="SET NULL"), nullable=True
    )
    type: Mapped[NotificationType] = mapped_column(notification_type, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    # `metadata` é reservado pelo SQLAlchemy; a coluna mantém o nome exigido.
    event_metadata: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Não são serializados em `NotificationRead`; evita carregar User/Ticket em
    # cada listagem de notificações. Podem ser acessados sob demanda.
    user = relationship("User", lazy="select")
    ticket = relationship("Ticket", lazy="select")

    @property
    def is_read(self) -> bool:
        return self.read_at is not None

    def __repr__(self) -> str:  # pragma: no cover - depuração
        return f"<Notification {self.type} user={self.user_id}>"
