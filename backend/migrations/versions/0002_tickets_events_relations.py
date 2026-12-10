"""tickets, ticket_sequences, ticket_relations, ticket_events

Revision ID: 0002_tickets
Revises: 0001_initial
Create Date: 2026-12-10

Fase 2 — núcleo de atendimentos.

Decisões de modelagem relevantes:
* Numeração: tabela `ticket_sequences` (uma linha por ano civil) consumida com
  `INSERT ... ON CONFLICT DO UPDATE ... RETURNING` — atômica, concorrente-segura
  e que nunca reduz o contador (números não são reutilizados).
* Descrição: JSONB com a estrutura do Tiptap. A coluna gerada
  `description_text` extrai o texto puro por imutável `kanzen_tiptap_text()`
  (evita pesquisar a representação JSON serializada) e recebe índice GIN
  trigram para pesquisa parcial eficiente.
* `sprint_id` já existe, porém **sem chave estrangeira**: a tabela `sprints`
  será criada na Fase 3 e a FK será adicionada então (mudança aditiva).
* Relacionamentos: índice único sobre `(LEAST(source, target),
  GREATEST(source, target))` impede duplicidade nos dois sentidos e a CHECK
  impede autorrelacionamento.
* Eventos: histórico imutável (nenhum endpoint de edição/exclusão) e
  `created_at` usa `clock_timestamp()` para que vários eventos da mesma
  transação recebam instantes distintos.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_tickets"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Extrai o texto puro de um documento Tiptap (JSONB) — usado pela coluna gerada
# `tickets.description_text`. Função IMMUTABLE para permitir coluna gerada.
TIPTAP_TEXT_FUNCTION = """
CREATE OR REPLACE FUNCTION kanzen_tiptap_text(doc jsonb)
RETURNS text
LANGUAGE sql
IMMUTABLE
STRICT
PARALLEL SAFE
AS $$
    WITH RECURSIVE walk(node) AS (
        SELECT doc
        UNION ALL
        SELECT child.node
        FROM walk w,
        LATERAL jsonb_array_elements(
            CASE jsonb_typeof(w.node)
                WHEN 'object' THEN COALESCE(w.node->'content', '[]'::jsonb)
                WHEN 'array' THEN w.node
                ELSE '[]'::jsonb
            END
        ) AS child(node)
    )
    SELECT COALESCE(string_agg(node->>'text', ' '), '')
    FROM walk
    WHERE jsonb_typeof(node) = 'object' AND node ? 'text'
$$
"""


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute(TIPTAP_TEXT_FUNCTION)

    # ------------------------------------------------------------------ #
    # Sequência anual de números de atendimento
    # ------------------------------------------------------------------ #
    op.create_table(
        "ticket_sequences",
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("last_number", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("year", name="pk_ticket_sequences"),
    )

    # ------------------------------------------------------------------ #
    # Atendimentos
    # ------------------------------------------------------------------ #
    op.create_table(
        "tickets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("number", sa.String(length=30), nullable=False),
        sa.Column("sequence_year", sa.Integer(), nullable=False),
        sa.Column("sequence_number", sa.BigInteger(), nullable=False),
        sa.Column("client_id", sa.Uuid(), nullable=False),
        sa.Column("requester", sa.String(length=200), nullable=False),
        sa.Column("description", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "description_text",
            sa.Text(),
            sa.Computed("kanzen_tiptap_text(description)", persisted=True),
            nullable=False,
        ),
        sa.Column(
            "label",
            sa.Enum(
                "DUVIDA",
                "CORRECAO",
                "CORRECAO_URGENTE",
                "CORRECAO_EMERGENCIAL",
                "EVOLUCAO",
                "EVOLUCAO_URGENTE",
                "EVOLUCAO_EMERGENCIAL",
                name="ticket_label",
                native_enum=False,
                length=40,
            ),
            nullable=False,
        ),
        sa.Column("assignee_id", sa.Uuid(), nullable=True),
        # Sem FK nesta fase: `sprints` será criada na Fase 3.
        sa.Column("sprint_id", sa.Uuid(), nullable=True),
        sa.Column(
            "location",
            sa.Enum(
                "BACKLOG",
                "SPRINT",
                name="ticket_location",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "BACKLOG",
                "TODO",
                "IN_PROGRESS",
                "BLOCKED",
                "HOMOLOGATION",
                "COMPLETED",
                "CANCELLED",
                name="ticket_status",
                native_enum=False,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("created_by_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_by_id", sa.Uuid(), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_by_id", sa.Uuid(), nullable=True),
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "label IN ('DUVIDA', 'CORRECAO', 'CORRECAO_URGENTE', "
            "'CORRECAO_EMERGENCIAL', 'EVOLUCAO', 'EVOLUCAO_URGENTE', "
            "'EVOLUCAO_EMERGENCIAL')",
            name="ck_tickets_label_valid",
        ),
        sa.CheckConstraint(
            "status IN ('BACKLOG', 'TODO', 'IN_PROGRESS', 'BLOCKED', "
            "'HOMOLOGATION', 'COMPLETED', 'CANCELLED')",
            name="ck_tickets_status_valid",
        ),
        sa.CheckConstraint(
            "location IN ('BACKLOG', 'SPRINT')",
            name="ck_tickets_location_valid",
        ),
        sa.ForeignKeyConstraint(
            ["client_id"], ["clients.id"], name="fk_tickets_client_id_clients",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["assignee_id"], ["users.id"], name="fk_tickets_assignee_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_id"], ["users.id"], name="fk_tickets_created_by_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["completed_by_id"], ["users.id"], name="fk_tickets_completed_by_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["cancelled_by_id"], ["users.id"], name="fk_tickets_cancelled_by_id_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_tickets"),
    )
    op.create_index("uq_tickets_number", "tickets", ["number"], unique=True)
    op.create_index("ix_tickets_client_id", "tickets", ["client_id"])
    op.create_index("ix_tickets_assignee_id", "tickets", ["assignee_id"])
    op.create_index("ix_tickets_created_at", "tickets", ["created_at"])
    op.create_index("ix_tickets_completed_at", "tickets", ["completed_at"])
    op.create_index("ix_tickets_status_location", "tickets", ["status", "location"])
    op.create_index(
        "ix_tickets_description_text",
        "tickets",
        ["description_text"],
        postgresql_using="gin",
        postgresql_ops={"description_text": "gin_trgm_ops"},
    )
    op.create_index(
        "ix_tickets_number_trgm",
        "tickets",
        ["number"],
        postgresql_using="gin",
        postgresql_ops={"number": "gin_trgm_ops"},
    )
    op.create_index(
        "ix_tickets_requester_trgm",
        "tickets",
        ["requester"],
        postgresql_using="gin",
        postgresql_ops={"requester": "gin_trgm_ops"},
    )

    # Índices trigram para a pesquisa global (razão social/nome fantasia).
    op.create_index(
        "ix_clients_legal_name_trgm",
        "clients",
        ["legal_name"],
        postgresql_using="gin",
        postgresql_ops={"legal_name": "gin_trgm_ops"},
    )
    op.create_index(
        "ix_clients_trade_name_trgm",
        "clients",
        ["trade_name"],
        postgresql_using="gin",
        postgresql_ops={"trade_name": "gin_trgm_ops"},
    )

    # ------------------------------------------------------------------ #
    # Relacionamentos entre atendimentos
    # ------------------------------------------------------------------ #
    op.create_table(
        "ticket_relations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source_ticket_id", sa.Uuid(), nullable=False),
        sa.Column("target_ticket_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "source_ticket_id <> target_ticket_id",
            name="ck_ticket_relations_no_self",
        ),
        sa.ForeignKeyConstraint(
            ["source_ticket_id"],
            ["tickets.id"],
            name="fk_ticket_relations_source_ticket_id_tickets",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["target_ticket_id"],
            ["tickets.id"],
            name="fk_ticket_relations_target_ticket_id_tickets",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            name="fk_ticket_relations_created_by_id_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ticket_relations"),
    )
    op.create_index(
        "ix_ticket_relations_source_ticket_id",
        "ticket_relations",
        ["source_ticket_id"],
    )
    op.create_index(
        "ix_ticket_relations_target_ticket_id",
        "ticket_relations",
        ["target_ticket_id"],
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_ticket_relations_pair "
        "ON ticket_relations "
        "(LEAST(source_ticket_id, target_ticket_id), "
        "GREATEST(source_ticket_id, target_ticket_id))"
    )

    # ------------------------------------------------------------------ #
    # Eventos de auditoria (histórico imutável)
    # ------------------------------------------------------------------ #
    op.create_table(
        "ticket_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("ticket_id", sa.Uuid(), nullable=False),
        sa.Column(
            "event_type",
            sa.Enum(
                "TICKET_CREATED",
                "TICKET_UPDATED",
                "TICKET_LABEL_CHANGED",
                "TICKET_ASSIGNEE_CHANGED",
                "TICKET_CANCELLED",
                "TICKET_RELATION_CREATED",
                "TICKET_RELATION_REMOVED",
                name="ticket_event_type",
                native_enum=False,
                length=50,
            ),
            nullable=False,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            # Instante distinto por evento, mesmo na mesma transação.
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.Column("old_values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("new_values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(
            ["ticket_id"], ["tickets.id"], name="fk_ticket_events_ticket_id_tickets",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_ticket_events_user_id_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ticket_events"),
    )
    op.create_index("ix_ticket_events_ticket_id", "ticket_events", ["ticket_id"])
    op.create_index(
        "ix_tickets_events_ticket_created",
        "ticket_events",
        ["ticket_id", "created_at"],
    )
    op.create_index("ix_tickets_events_user_id", "ticket_events", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_tickets_events_user_id", table_name="ticket_events")
    op.drop_index("ix_tickets_events_ticket_created", table_name="ticket_events")
    op.drop_index("ix_ticket_events_ticket_id", table_name="ticket_events")
    op.drop_table("ticket_events")

    op.drop_index("uq_ticket_relations_pair", table_name="ticket_relations")
    op.drop_index("ix_ticket_relations_target_ticket_id", table_name="ticket_relations")
    op.drop_index("ix_ticket_relations_source_ticket_id", table_name="ticket_relations")
    op.drop_table("ticket_relations")

    op.drop_index("ix_clients_trade_name_trgm", table_name="clients")
    op.drop_index("ix_clients_legal_name_trgm", table_name="clients")

    op.drop_index("ix_tickets_requester_trgm", table_name="tickets")
    op.drop_index("ix_tickets_number_trgm", table_name="tickets")
    op.drop_index("ix_tickets_description_text", table_name="tickets")
    op.drop_index("ix_tickets_status_location", table_name="tickets")
    op.drop_index("ix_tickets_completed_at", table_name="tickets")
    op.drop_index("ix_tickets_created_at", table_name="tickets")
    op.drop_index("ix_tickets_assignee_id", table_name="tickets")
    op.drop_index("ix_tickets_client_id", table_name="tickets")
    op.drop_index("uq_tickets_number", table_name="tickets")
    op.drop_table("tickets")

    op.drop_table("ticket_sequences")

    # A extensão `pg_trgm` é mantida (pode ser usada por outros objetos).
    op.execute("DROP FUNCTION IF EXISTS kanzen_tiptap_text(jsonb)")
