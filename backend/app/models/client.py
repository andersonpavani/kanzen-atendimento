"""Entidade Client."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Index, String, column, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.db.base import Base


class Client(Base):
    __tablename__ = "clients"
    # Nomes de índices iguais aos das migrations (evita drift no autogenerate).
    __table_args__ = (
        Index("uq_clients_cnpj", "cnpj", unique=True),
        Index(
            "ix_clients_legal_name_search",
            func.kanzen_unaccent(func.lower(column("legal_name"))).label("legal_name_search"),
            postgresql_using="gin",
            postgresql_ops={"legal_name_search": "gin_trgm_ops"},
        ),
        Index(
            "ix_clients_trade_name_search",
            func.kanzen_unaccent(func.lower(column("trade_name"))).label("trade_name_search"),
            postgresql_using="gin",
            postgresql_ops={"trade_name_search": "gin_trgm_ops"},
        ),
        Index(
            "ix_clients_cnpj_trgm",
            "cnpj",
            postgresql_using="gin",
            postgresql_ops={"cnpj": "gin_trgm_ops"},
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    legal_name: Mapped[str] = mapped_column(String(255), nullable=False)
    trade_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # CNPJ normalizado (somente dígitos), restrição de unicidade.
    cnpj: Mapped[str] = mapped_column(String(14), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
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

    def __repr__(self) -> str:
        return f"<Client {self.legal_name} ({self.cnpj})>"
