"""Entidade TicketRelation — vínculos entre atendimentos (bidirecionais).

A ordem dos IDs é irrelevante para a unicidade: um índice único sobre
`(LEAST(source, target), GREATEST(source, target))` impede duplicidade nos dois
sentidos, e a CHECK constraint impede autorrelacionamento.
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.db.base import Base


class TicketRelation(Base):
    __tablename__ = "ticket_relations"
    __table_args__ = (
        CheckConstraint("source_ticket_id <> target_ticket_id", name="no_self"),
        Index(
            "uq_ticket_relations_pair",
            func.least("source_ticket_id", "target_ticket_id"),
            func.greatest("source_ticket_id", "target_ticket_id"),
            unique=True,
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    source_ticket_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_ticket_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    created_by = relationship("User", lazy="selectin")

    def __repr__(self) -> str:
        return f"<TicketRelation {self.source_ticket_id} -> {self.target_ticket_id}>"
