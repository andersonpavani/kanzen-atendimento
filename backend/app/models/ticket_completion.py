"""Histórico de ciclos de conclusão/reabertura de um atendimento.

Cada linha representa um ciclo: a conclusão (`completed_at`/`completed_by_id`)
nunca é sobrescrita. Ao reabrir, a própria linha recebe os dados da reabertura
(`reopened_at`, `reopened_by_id` e o destino escolhido). Uma nova conclusão
após a reabertura cria uma nova linha com `cycle_number` incrementado.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.db.base import Base


class TicketCompletion(Base):
    __tablename__ = "ticket_completions"
    __table_args__ = (
        UniqueConstraint("ticket_id", "cycle_number", name="uq_ticket_completions_cycle"),
        Index("ix_ticket_completions_ticket_completed", "ticket_id", "completed_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    ticket_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sprint_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("sprints.id", ondelete="SET NULL"), nullable=True
    )
    cycle_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    reopened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reopened_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    reopen_target_location: Mapped[str | None] = mapped_column(String(20), nullable=True)
    reopen_target_sprint_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("sprints.id", ondelete="SET NULL"), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    completed_by = relationship("User", foreign_keys=[completed_by_id], lazy="selectin")
    reopened_by = relationship("User", foreign_keys=[reopened_by_id], lazy="selectin")
    sprint = relationship("Sprint", foreign_keys=[sprint_id], lazy="selectin")
    reopen_target_sprint = relationship(
        "Sprint", foreign_keys=[reopen_target_sprint_id], lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<TicketCompletion ticket={self.ticket_id} cycle={self.cycle_number}>"
