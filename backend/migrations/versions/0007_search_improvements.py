"""pesquisa global sem acentos e índices de busca normalizados

Revision ID: 0007_search
Revises: 0006_integrity
Create Date: 2026-12-10

Fase 6 — evolução da pesquisa.

* Habilita a extensão `unaccent` (incluída na imagem oficial do PostgreSQL).
* Cria `kanzen_unaccent(text)`, função SQL `IMMUTABLE` que delega ao dicionário
  `unaccent`. A função é imutável para permitir uso em índices (o `unaccent`
  nativo é apenas `STABLE`).
* Substitui os índices trigram sobre texto "cru" por índices GIN sobre
  `kanzen_unaccent(lower(coluna))` em `clients.legal_name`,
  `clients.trade_name`, `tickets.requester` e `tickets.description_text`.
  A expressão é exatamente a usada pelas consultas, o que mantém a busca
  parcial (`ILIKE '%termo%'`) indexada.
* Mantém os índices de número (`tickets.number`) e CNPJ (`clients.cnpj`), que
  não precisam de normalização de acentos.

A migration é aditiva em relação aos dados: não altera nem remove registros.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0007_search"
down_revision: str | None = "0006_integrity"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UNACCENT_FUNCTION = """
CREATE OR REPLACE FUNCTION kanzen_unaccent(value text)
RETURNS text
LANGUAGE sql
IMMUTABLE
PARALLEL SAFE
STRICT
AS $$
    SELECT public.unaccent('public.unaccent'::regdictionary, value)
$$
"""

# (nome do índice, tabela, expressão, operador) — um índice GIN trigram por um
# único operador textual. A expressão precisa ser idêntica à usada em
# `app.utils.search.search_like`.
NEW_INDEXES: tuple[tuple[str, str, str], ...] = (
    (
        "ix_clients_legal_name_search",
        "clients",
        "kanzen_unaccent(lower(legal_name))",
    ),
    (
        "ix_clients_trade_name_search",
        "clients",
        "kanzen_unaccent(lower(trade_name))",
    ),
    (
        "ix_tickets_requester_search",
        "tickets",
        "kanzen_unaccent(lower(requester))",
    ),
    (
        "ix_tickets_description_search",
        "tickets",
        "kanzen_unaccent(lower(description_text))",
    ),
)

# Índices anteriores, recriados no downgrade para restaurar o estado da 0006.
OLD_INDEXES: tuple[tuple[str, str, str], ...] = (
    ("ix_clients_legal_name_trgm", "clients", "legal_name"),
    ("ix_clients_trade_name_trgm", "clients", "trade_name"),
    ("ix_tickets_requester_trgm", "tickets", "requester"),
    ("ix_tickets_description_text", "tickets", "description_text"),
)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")
    op.execute(UNACCENT_FUNCTION)

    for name, _table, _column in OLD_INDEXES:
        op.execute(f'DROP INDEX IF EXISTS "{name}"')

    for name, table, expression in NEW_INDEXES:
        op.execute(f'CREATE INDEX "{name}" ON "{table}" USING gin ({expression} gin_trgm_ops)')


def downgrade() -> None:
    for name, _table, _expression in NEW_INDEXES:
        op.execute(f'DROP INDEX IF EXISTS "{name}"')

    for name, table, column in OLD_INDEXES:
        op.execute(f'CREATE INDEX "{name}" ON "{table}" USING gin ("{column}" gin_trgm_ops)')

    op.execute("DROP FUNCTION IF EXISTS kanzen_unaccent(text)")
    # A extensão `unaccent` é preservada (mesma política adotada para pg_trgm).
