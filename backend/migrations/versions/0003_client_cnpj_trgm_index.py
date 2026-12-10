"""Índice trigram para pesquisa parcial por CNPJ.

Revision ID: 0003_client_cnpj_trgm
Revises: 0002_tickets
Create Date: 2026-12-10

A pesquisa global compara o CNPJ por dígitos com `LIKE '%...%'`. O índice GIN
trigram (`pg_trgm`, criado na 0002) torna essa busca parcial eficiente também
para CNPJ. Migração puramente aditiva (não altera dados nem a 0002).
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0003_client_cnpj_trgm"
down_revision: str | None = "0002_tickets"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_clients_cnpj_trgm",
        "clients",
        ["cnpj"],
        postgresql_using="gin",
        postgresql_ops={"cnpj": "gin_trgm_ops"},
    )


def downgrade() -> None:
    op.drop_index("ix_clients_cnpj_trgm", table_name="clients")
