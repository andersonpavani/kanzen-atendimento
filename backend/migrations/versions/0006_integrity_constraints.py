"""constraints de integridade do ciclo de vida dos atendimentos

Revision ID: 0006_integrity
Revises: 0005_comments_files_notifs
Create Date: 2026-12-10

Fase 5 — consolidação. Reforça no banco invariantes que já eram garantidas
pela aplicação:

* `IN_PROGRESS` exige responsável;
* `COMPLETED` exige data e usuário de conclusão (e os dois campos andam juntos);
* `CANCELLED` exige data, usuário e justificativa não vazia (e os campos de
  data/usuário andam juntos).

São constraints puramente aditivas e compatíveis com os dados existentes. O
`downgrade` remove apenas as constraints desta revisão.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0006_integrity"
down_revision: str | None = "0005_comments_files_notifs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CONSTRAINTS: tuple[tuple[str, str], ...] = (
    (
        "ck_tickets_in_progress_requires_assignee",
        "status <> 'IN_PROGRESS' OR assignee_id IS NOT NULL",
    ),
    (
        "ck_tickets_completed_requires_data",
        "status <> 'COMPLETED'"
        " OR (completed_at IS NOT NULL AND completed_by_id IS NOT NULL)",
    ),
    (
        "ck_tickets_completion_pair",
        "(completed_at IS NULL AND completed_by_id IS NULL)"
        " OR (completed_at IS NOT NULL AND completed_by_id IS NOT NULL)",
    ),
    (
        "ck_tickets_cancelled_requires_data",
        "status <> 'CANCELLED'"
        " OR (cancelled_at IS NOT NULL"
        " AND cancelled_by_id IS NOT NULL"
        " AND cancellation_reason IS NOT NULL"
        " AND length(btrim(cancellation_reason)) > 0)",
    ),
    (
        "ck_tickets_cancellation_pair",
        "(cancelled_at IS NULL AND cancelled_by_id IS NULL)"
        " OR (cancelled_at IS NOT NULL AND cancelled_by_id IS NOT NULL)",
    ),
)


def upgrade() -> None:
    for name, condition in CONSTRAINTS:
        op.create_check_constraint(name, "tickets", condition)


def downgrade() -> None:
    for name, _ in reversed(CONSTRAINTS):
        op.drop_constraint(name, "tickets", type_="check")
