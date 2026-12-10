"""Auditoria das operações de Sprint.

Os eventos são imutáveis pela aplicação e gravados na mesma transação da
operação. `sprint_id` é anulável com `ON DELETE SET NULL` para que o histórico
de exclusão sobreviva à remoção da Sprint (o nome e o identificador originais
ficam preservados nos metadados).
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.db.base import Base
from app.models.sprint import sprint_event_type


class SprintEvent(Base):
    __tablename__ = "sprint_events"
    __table_args__ = (
        Index("ix_sprint_events_sprint_created", "sprint_id", "created_at"),
        Index("ix_sprint_events_user_id", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    sprint_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("sprints.id", ondelete="SET NULL"), nullable=True, index=True
    )
    event_type: Mapped[str] = mapped_column(sprint_event_type, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.clock_timestamp()
    )
    old_values: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    new_values: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    event_metadata: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSONB, nullable=True)

    user = relationship("User", lazy="selectin")

    def __repr__(self) -> str:
        return f"<SprintEvent {self.event_type} sprint={self.sprint_id}>"
