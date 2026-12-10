"""Entidade TicketAttachment — metadados dos arquivos anexados (Fase 4).

O conteúdo binário NUNCA é armazenado no PostgreSQL: apenas os metadados e a
chave física (`storage_key`) resolvida pela camada de armazenamento.
A exclusão é lógica; o arquivo físico é removido apenas pela rotina de
retenção/limpeza.
"""

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.db.base import Base


class TicketAttachment(Base):
    __tablename__ = "ticket_attachments"
    __table_args__ = (
        CheckConstraint("file_size > 0", name="file_size_positive"),
        Index("ix_ticket_attachments_ticket_created", "ticket_id", "created_at"),
        Index("ix_ticket_attachments_ticket_deleted", "ticket_id", "deleted_at"),
        Index("ix_ticket_attachments_uploaded_by_id", "uploaded_by_id"),
        Index("ix_ticket_attachments_deleted_by_id", "deleted_by_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    ticket_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False, unique=True)
    mime_type: Mapped[str] = mapped_column(String(255), nullable=False)
    file_extension: Mapped[str] = mapped_column(String(20), nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    uploaded_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    # Momento em que o arquivo físico foi removido pela rotina de retenção.
    file_removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    uploaded_by = relationship("User", foreign_keys=[uploaded_by_id], lazy="selectin")
    deleted_by = relationship("User", foreign_keys=[deleted_by_id], lazy="selectin")

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    @property
    def category(self) -> str:
        from app.core.attachments import format_for_extension

        fmt = format_for_extension(self.file_extension)
        return fmt.category.value if fmt is not None else "OTHER"

    @property
    def inline_viewable(self) -> bool:
        from app.core.attachments import format_for_extension

        fmt = format_for_extension(self.file_extension)
        return bool(fmt is not None and fmt.inline)

    def __repr__(self) -> str:  # pragma: no cover - depuração
        return f"<TicketAttachment {self.original_filename} ticket={self.ticket_id}>"
