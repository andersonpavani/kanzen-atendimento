"""sprints, kanban, histórico de conclusões e auditoria de Sprint

Revision ID: 0004_sprints_kanban
Revises: 0003_client_cnpj_trgm
Create Date: 2026-12-10

Fase 3 — Sprints e quadro Kanban.

Decisões de modelagem relevantes:
* `sprints` com estados OPEN/CLOSED; várias Sprints podem estar abertas.
* `tickets.sprint_id` passa a ter FK (a coluna já existia sem FK na Fase 2).
* `tickets.board_position` guarda a posição fracionária do card na fila,
  permitindo inserir/reordenar sem reindexar toda a fila.
* Check de consistência garante que backlog não tenha Sprint/posição e que
  atendimentos em Sprint sempre tenham Sprint e posição.
* `ticket_completions` preserva cada ciclo de conclusão/reabertura; a conclusão
  anterior nunca é sobrescrita.
* `ticket_events` ganha colunas explícitas de origem/destino/estado para a
  auditoria das movimentações.
* `sprint_events` audita operações que não possuem atendimento associado
  (criação, edição, encerramento e exclusão de Sprint). A FK é anulável para
  preservar o evento de exclusão.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_sprints_kanban"
down_revision: str | None = "0003_client_cnpj_trgm"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BOARD_STATUSES = "('TODO', 'IN_PROGRESS', 'BLOCKED', 'HOMOLOGATION', 'COMPLETED')"


def upgrade() -> None:
    # ------------------------------------------------------------------ #
    # Sprints
    # ------------------------------------------------------------------ #
    op.create_table(
        "sprints",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "status",
            sa.Enum("OPEN", "CLOSED", name="sprint_status", native_enum=False, length=20),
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
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_by_id", sa.Uuid(), nullable=True),
        sa.CheckConstraint("status IN ('OPEN', 'CLOSED')", name="ck_sprints_status_valid"),
        sa.ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            name="fk_sprints_created_by_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["closed_by_id"],
            ["users.id"],
            name="fk_sprints_closed_by_id_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_sprints"),
    )
    op.create_index("ix_sprints_status", "sprints", ["status"])
    op.create_index("ix_sprints_created_at", "sprints", ["created_at"])

    # ------------------------------------------------------------------ #
    # Relação Ticket → Sprint e posição no Kanban
    # ------------------------------------------------------------------ #
    op.add_column("tickets", sa.Column("board_position", sa.Float(), nullable=True))

    # Dados da Fase 2 permanecem no backlog (sprint_id/board_position nulos).
    # A normalização abaixo é apenas defensiva para eventuais linhas órfãs.
    op.execute(
        "UPDATE tickets SET board_position = 0 WHERE location = 'SPRINT' AND board_position IS NULL"
    )

    op.create_index("ix_tickets_sprint_id", "tickets", ["sprint_id"])
    op.create_index(
        "ix_tickets_sprint_status_position",
        "tickets",
        ["sprint_id", "status", "board_position"],
    )
    op.create_foreign_key(
        "fk_tickets_sprint_id_sprints",
        "tickets",
        "sprints",
        ["sprint_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "ck_tickets_sprint_consistency",
        "tickets",
        "(location = 'BACKLOG' AND sprint_id IS NULL "
        "AND status IN ('BACKLOG', 'CANCELLED')) "
        "OR (location = 'SPRINT' AND sprint_id IS NOT NULL "
        f"AND status IN {BOARD_STATUSES[:-1]}, 'CANCELLED') "
        "AND board_position IS NOT NULL)",
    )

    # ------------------------------------------------------------------ #
    # Histórico de ciclos de conclusão/reabertura
    # ------------------------------------------------------------------ #
    op.create_table(
        "ticket_completions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("ticket_id", sa.Uuid(), nullable=False),
        sa.Column("sprint_id", sa.Uuid(), nullable=True),
        sa.Column("cycle_number", sa.Integer(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_by_id", sa.Uuid(), nullable=False),
        sa.Column("reopened_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reopened_by_id", sa.Uuid(), nullable=True),
        sa.Column("reopen_target_location", sa.String(length=20), nullable=True),
        sa.Column("reopen_target_sprint_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            name="fk_ticket_completions_ticket_id_tickets",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["sprint_id"],
            ["sprints.id"],
            name="fk_ticket_completions_sprint_id_sprints",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["completed_by_id"],
            ["users.id"],
            name="fk_ticket_completions_completed_by_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reopened_by_id"],
            ["users.id"],
            name="fk_ticket_completions_reopened_by_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reopen_target_sprint_id"],
            ["sprints.id"],
            name="fk_ticket_completions_reopen_target_sprint_id_sprints",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ticket_completions"),
        sa.UniqueConstraint("ticket_id", "cycle_number", name="uq_ticket_completions_cycle"),
    )
    op.create_index("ix_ticket_completions_ticket_id", "ticket_completions", ["ticket_id"])
    op.create_index(
        "ix_ticket_completions_ticket_completed",
        "ticket_completions",
        ["ticket_id", "completed_at"],
    )

    # Compatibilidade: conclusões anteriores à criação da tabela viram ciclo 1.
    op.execute(
        "INSERT INTO ticket_completions "
        "(id, ticket_id, sprint_id, cycle_number, completed_at, completed_by_id, created_at) "
        "SELECT gen_random_uuid(), id, sprint_id, 1, completed_at, completed_by_id, now() "
        "FROM tickets WHERE completed_at IS NOT NULL AND completed_by_id IS NOT NULL"
    )

    # ------------------------------------------------------------------ #
    # Colunas explícitas de auditoria no TicketEvent
    # ------------------------------------------------------------------ #
    op.add_column("ticket_events", sa.Column("source_sprint_id", sa.Uuid(), nullable=True))
    op.add_column("ticket_events", sa.Column("target_sprint_id", sa.Uuid(), nullable=True))
    op.add_column("ticket_events", sa.Column("old_status", sa.String(length=30), nullable=True))
    op.add_column("ticket_events", sa.Column("new_status", sa.String(length=30), nullable=True))
    op.add_column("ticket_events", sa.Column("old_location", sa.String(length=20), nullable=True))
    op.add_column("ticket_events", sa.Column("new_location", sa.String(length=20), nullable=True))
    op.create_foreign_key(
        "fk_ticket_events_source_sprint_id_sprints",
        "ticket_events",
        "sprints",
        ["source_sprint_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_ticket_events_target_sprint_id_sprints",
        "ticket_events",
        "sprints",
        ["target_sprint_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # ------------------------------------------------------------------ #
    # Auditoria de Sprint
    # ------------------------------------------------------------------ #
    op.create_table(
        "sprint_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("sprint_id", sa.Uuid(), nullable=True),
        sa.Column(
            "event_type",
            sa.Enum(
                "SPRINT_CREATED",
                "SPRINT_UPDATED",
                "SPRINT_CLOSED",
                "SPRINT_DELETED",
                name="sprint_event_type",
                native_enum=False,
                length=50,
            ),
            nullable=False,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.Column("old_values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("new_values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(
            ["sprint_id"],
            ["sprints.id"],
            name="fk_sprint_events_sprint_id_sprints",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_sprint_events_user_id_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_sprint_events"),
    )
    op.create_index("ix_sprint_events_sprint_id", "sprint_events", ["sprint_id"])
    op.create_index("ix_sprint_events_sprint_created", "sprint_events", ["sprint_id", "created_at"])
    op.create_index("ix_sprint_events_user_id", "sprint_events", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_sprint_events_user_id", table_name="sprint_events")
    op.drop_index("ix_sprint_events_sprint_created", table_name="sprint_events")
    op.drop_index("ix_sprint_events_sprint_id", table_name="sprint_events")
    op.drop_table("sprint_events")

    op.drop_constraint(
        "fk_ticket_events_target_sprint_id_sprints", "ticket_events", type_="foreignkey"
    )
    op.drop_constraint(
        "fk_ticket_events_source_sprint_id_sprints", "ticket_events", type_="foreignkey"
    )
    op.drop_column("ticket_events", "new_location")
    op.drop_column("ticket_events", "old_location")
    op.drop_column("ticket_events", "new_status")
    op.drop_column("ticket_events", "old_status")
    op.drop_column("ticket_events", "target_sprint_id")
    op.drop_column("ticket_events", "source_sprint_id")

    op.drop_index("ix_ticket_completions_ticket_completed", table_name="ticket_completions")
    op.drop_index("ix_ticket_completions_ticket_id", table_name="ticket_completions")
    op.drop_table("ticket_completions")

    op.drop_constraint("ck_tickets_sprint_consistency", "tickets", type_="check")
    op.drop_constraint("fk_tickets_sprint_id_sprints", "tickets", type_="foreignkey")
    op.drop_index("ix_tickets_sprint_status_position", table_name="tickets")
    op.drop_index("ix_tickets_sprint_id", table_name="tickets")
    op.drop_column("tickets", "board_position")

    op.drop_index("ix_sprints_created_at", table_name="sprints")
    op.drop_index("ix_sprints_status", table_name="sprints")
    op.drop_table("sprints")
