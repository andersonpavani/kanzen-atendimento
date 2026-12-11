"""Entidade Ticket (atendimento) e enums de ciclo de vida.

`location` distingue BACKLOG de SPRINT; `sprint_id` referencia a Sprint atual
(quando houver) e `board_position` guarda a posição do card na fila do Kanban.
As filas são os valores de `TicketStatus` (TODO, IN_PROGRESS, BLOCKED,
HOMOLOGATION e COMPLETED). `BACKLOG` e `CANCELLED` representam,
respectivamente, a área global e o encerramento fora do fluxo operacional.
"""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Computed,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    column,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.core.labels import LABEL_VALUES, TicketLabel
from app.db.base import Base


class TicketLocation(StrEnum):
    """Onde o atendimento está (área global de trabalho)."""

    BACKLOG = "BACKLOG"
    SPRINT = "SPRINT"


class TicketStatus(StrEnum):
    """Situação operacional do atendimento.

    Nesta fase apenas `BACKLOG` e `CANCELLED` são utilizados; os demais estados
    existem na modelagem para a evolução com sprints/Kanban.
    """

    BACKLOG = "BACKLOG"
    TODO = "TODO"
    IN_PROGRESS = "IN_PROGRESS"
    BLOCKED = "BLOCKED"
    HOMOLOGATION = "HOMOLOGATION"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class TicketEventType(StrEnum):
    """Tipos de evento de auditoria (histórico imutável)."""

    TICKET_CREATED = "TICKET_CREATED"
    TICKET_UPDATED = "TICKET_UPDATED"
    TICKET_LABEL_CHANGED = "TICKET_LABEL_CHANGED"
    TICKET_ASSIGNEE_CHANGED = "TICKET_ASSIGNEE_CHANGED"
    TICKET_CANCELLED = "TICKET_CANCELLED"
    TICKET_RELATION_CREATED = "TICKET_RELATION_CREATED"
    TICKET_RELATION_REMOVED = "TICKET_RELATION_REMOVED"
    # Fase 3 — Sprints e Kanban
    TICKET_ADDED_TO_SPRINT = "TICKET_ADDED_TO_SPRINT"
    TICKET_REMOVED_FROM_SPRINT = "TICKET_REMOVED_FROM_SPRINT"
    TICKET_TRANSFERRED_BETWEEN_SPRINTS = "TICKET_TRANSFERRED_BETWEEN_SPRINTS"
    TICKET_MOVED = "TICKET_MOVED"
    TICKET_COMPLETED = "TICKET_COMPLETED"
    TICKET_REOPENED = "TICKET_REOPENED"
    TICKET_POSITION_CHANGED = "TICKET_POSITION_CHANGED"
    # Fase 4 — comentários e anexos
    TICKET_COMMENT_CREATED = "TICKET_COMMENT_CREATED"
    TICKET_COMMENT_UPDATED = "TICKET_COMMENT_UPDATED"
    TICKET_COMMENT_DELETED = "TICKET_COMMENT_DELETED"
    TICKET_ATTACHMENT_UPLOADED = "TICKET_ATTACHMENT_UPLOADED"
    TICKET_ATTACHMENT_DELETED = "TICKET_ATTACHMENT_DELETED"


def _enum(name: str, members: list[str], length: int) -> Enum:
    """Enum armazenado como VARCHAR (sem tipo nativo), como na Fase 1."""
    return Enum(
        *members,
        name=name,
        native_enum=False,
        length=length,
    )


ticket_status_type = _enum("ticket_status", [member.value for member in TicketStatus], length=30)
ticket_location_type = _enum(
    "ticket_location", [member.value for member in TicketLocation], length=20
)
ticket_label_type = _enum("ticket_label", list(LABEL_VALUES), length=40)
ticket_event_type = _enum(
    "ticket_event_type", [member.value for member in TicketEventType], length=50
)

STATUS_VALUES = ", ".join(f"'{member.value}'" for member in TicketStatus)
LOCATION_VALUES = ", ".join(f"'{member.value}'" for member in TicketLocation)
LABEL_VALUES_SQL = ", ".join(f"'{value}'" for value in LABEL_VALUES)

# Filas operacionais do Kanban (fixas, nesta ordem).
BOARD_STATUSES: tuple[TicketStatus, ...] = (
    TicketStatus.TODO,
    TicketStatus.IN_PROGRESS,
    TicketStatus.BLOCKED,
    TicketStatus.HOMOLOGATION,
    TicketStatus.COMPLETED,
)
BOARD_STATUS_VALUES = ", ".join(f"'{member.value}'" for member in BOARD_STATUSES)
BACKLOG_STATUS_VALUES = f"'{TicketStatus.BACKLOG.value}', '{TicketStatus.CANCELLED.value}'"


class Ticket(Base):
    __tablename__ = "tickets"
    __table_args__ = (
        CheckConstraint(f"label IN ({LABEL_VALUES_SQL})", name="label_valid"),
        CheckConstraint(f"status IN ({STATUS_VALUES})", name="status_valid"),
        CheckConstraint(f"location IN ({LOCATION_VALUES})", name="location_valid"),
        # Backlog não tem Sprint nem posição de quadro; Sprint sempre tem ambos.
        CheckConstraint(
            f"(location = 'BACKLOG' AND sprint_id IS NULL AND status IN ({BACKLOG_STATUS_VALUES}))"
            f" OR (location = 'SPRINT' AND sprint_id IS NOT NULL"
            f" AND status IN ({BOARD_STATUS_VALUES}, '{TicketStatus.CANCELLED.value}')"
            " AND board_position IS NOT NULL)",
            name="sprint_consistency",
        ),
        # Invariantes de ciclo de vida também garantidas pelo banco.
        CheckConstraint(
            "status <> 'IN_PROGRESS' OR assignee_id IS NOT NULL",
            name="in_progress_requires_assignee",
        ),
        CheckConstraint(
            "status <> 'COMPLETED' OR (completed_at IS NOT NULL AND completed_by_id IS NOT NULL)",
            name="completed_requires_data",
        ),
        CheckConstraint(
            "(completed_at IS NULL AND completed_by_id IS NULL)"
            " OR (completed_at IS NOT NULL AND completed_by_id IS NOT NULL)",
            name="completion_pair",
        ),
        CheckConstraint(
            "status <> 'CANCELLED' OR (cancelled_at IS NOT NULL"
            " AND cancelled_by_id IS NOT NULL"
            " AND cancellation_reason IS NOT NULL"
            " AND length(btrim(cancellation_reason)) > 0)",
            name="cancelled_requires_data",
        ),
        CheckConstraint(
            "(cancelled_at IS NULL AND cancelled_by_id IS NULL)"
            " OR (cancelled_at IS NOT NULL AND cancelled_by_id IS NOT NULL)",
            name="cancellation_pair",
        ),
        Index("uq_tickets_number", "number", unique=True),
        # Pesquisa textual (pg_trgm) sobre o texto plano extraído da descrição,
        # normalizado (sem acentos e em minúsculas) pela função imutável
        # `kanzen_unaccent()` criada na migration 0007.
        Index(
            "ix_tickets_description_search",
            func.kanzen_unaccent(func.lower(column("description_text"))).label(
                "description_search"
            ),
            postgresql_using="gin",
            postgresql_ops={"description_search": "gin_trgm_ops"},
        ),
        Index(
            "ix_tickets_number_trgm",
            "number",
            postgresql_using="gin",
            postgresql_ops={"number": "gin_trgm_ops"},
        ),
        Index(
            "ix_tickets_requester_search",
            func.kanzen_unaccent(func.lower(column("requester"))).label("requester_search"),
            postgresql_using="gin",
            postgresql_ops={"requester_search": "gin_trgm_ops"},
        ),
        Index("ix_tickets_created_at", "created_at"),
        Index("ix_tickets_completed_at", "completed_at"),
        Index("ix_tickets_status_location", "status", "location"),
        Index("ix_tickets_sprint_status_position", "sprint_id", "status", "board_position"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    number: Mapped[str] = mapped_column(String(30), nullable=False)
    sequence_year: Mapped[int] = mapped_column(Integer, nullable=False)
    sequence_number: Mapped[int] = mapped_column(BigInteger, nullable=False)

    client_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("clients.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    requester: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    # Texto plano derivado da descrição (coluna gerada no banco) — base da
    # pesquisa textual. Mantida em sincronia pelo PostgreSQL, não pela aplicação.
    description_text: Mapped[str] = mapped_column(
        Text,
        Computed("kanzen_tiptap_text(description)", persisted=True),
        nullable=False,
    )

    label: Mapped[TicketLabel] = mapped_column(ticket_label_type, nullable=False)
    assignee_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=True, index=True
    )

    sprint_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("sprints.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    # Posição persistente do card na fila do Kanban (apenas em SPRINT).
    # Valores fracionários permitem inserir entre dois cards sem reindexar a fila.
    board_position: Mapped[float | None] = mapped_column(Float, nullable=True)

    location: Mapped[TicketLocation] = mapped_column(
        ticket_location_type, nullable=False, default=TicketLocation.BACKLOG
    )
    status: Mapped[TicketStatus] = mapped_column(
        ticket_status_type, nullable=False, default=TicketStatus.BACKLOG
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

    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )

    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    client = relationship("Client", foreign_keys=[client_id], lazy="selectin")
    sprint = relationship(
        "Sprint", back_populates="tickets", foreign_keys=[sprint_id], lazy="selectin"
    )
    assignee = relationship("User", foreign_keys=[assignee_id], lazy="selectin")
    created_by = relationship("User", foreign_keys=[created_by_id], lazy="selectin")
    completed_by = relationship("User", foreign_keys=[completed_by_id], lazy="selectin")
    cancelled_by = relationship("User", foreign_keys=[cancelled_by_id], lazy="selectin")

    @property
    def is_cancelled(self) -> bool:
        return self.status == TicketStatus.CANCELLED

    def __repr__(self) -> str:
        return f"<Ticket {self.number} ({self.status})>"
