#!/usr/bin/env python3
"""Benchmark reproduzível da pesquisa global (Fase 6).

Cria um banco ISOLADO `kanzen_perf` (nunca o de desenvolvimento), aplica as
migrations, gera uma massa sintética e executa `EXPLAIN (ANALYZE, BUFFERS)` nas
consultas da pesquisa rápida e da pesquisa avançada. Ao final, remove o banco
(use `--keep` para preservá-lo).

Uso:
    .venv/bin/python scripts/search_benchmark.py [--rows 20000] [--keep]

Variáveis:
    BENCHMARK_DATABASE_URL  URL do banco de benchmark (deve terminar em `_perf`).
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import time
from collections.abc import Callable

ROOT_DIR = pathlib.Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

DEFAULT_URL = "postgresql+psycopg://kanzen:kanzen_dev_password_2026@localhost:15432/kanzen_perf"


def _prepare_database() -> None:
    import psycopg
    from sqlalchemy.engine import make_url

    url = make_url(os.environ["DATABASE_URL"])
    database = url.database or ""
    assert database.endswith("_perf"), database
    admin_url = url.set(drivername="postgresql", database="postgres")
    with psycopg.connect(
        admin_url.render_as_string(hide_password=False), autocommit=True
    ) as connection:
        connection.execute(f'DROP DATABASE IF EXISTS "{database}" WITH (FORCE)')
        connection.execute(f'CREATE DATABASE "{database}"')

    from alembic import command
    from alembic.config import Config

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    command.upgrade(config, "head")


def _drop_database() -> None:
    import psycopg
    from sqlalchemy.engine import make_url

    url = make_url(os.environ["DATABASE_URL"])
    admin_url = url.set(drivername="postgresql", database="postgres")
    with psycopg.connect(
        admin_url.render_as_string(hide_password=False), autocommit=True
    ) as connection:
        connection.execute(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)')


def _seed(rows: int) -> None:
    from sqlalchemy import text

    from app.db.session import SessionLocal

    with SessionLocal() as db:
        user_id = db.scalar(
            text(
                "INSERT INTO users (id, name, email, password_hash, role, is_active,"
                " created_at, updated_at) VALUES (gen_random_uuid(), 'Benchmark',"
                " 'bench@kanzen.dev', 'x', 'ADMIN', true, now(), now()) RETURNING id"
            )
        )
        db.execute(
            text(
                "INSERT INTO clients (id, legal_name, trade_name, cnpj, is_active,"
                " created_at, updated_at) "
                "SELECT gen_random_uuid(), 'Cliente ' || g || ' Comércio Ltda',"
                " 'Fantasia ' || g, lpad((10000000000000 + g)::text, 14, '0'),"
                " true, now(), now() FROM generate_series(1, 200) g"
            )
        )
        db.execute(
            text(
                """
                INSERT INTO tickets (
                    id, number, sequence_year, sequence_number, client_id, requester,
                    description, label, assignee_id, sprint_id, board_position, location,
                    status, created_by_id, created_at, updated_at, completed_at,
                    completed_by_id, cancelled_at, cancelled_by_id, cancellation_reason
                )
                SELECT
                    gen_random_uuid(),
                    'ATD-2026-' || lpad(g::text, 6, '0'),
                    2026,
                    g,
                    (SELECT id FROM clients ORDER BY cnpj LIMIT 1 OFFSET (g % 200)),
                    'Solicitante ' || (g % 500) || CASE WHEN g % 7 = 0 THEN ' João' ELSE '' END,
                    jsonb_build_object(
                        'type', 'doc',
                        'content', jsonb_build_array(
                            jsonb_build_object(
                                'type', 'paragraph',
                                'content', jsonb_build_array(
                                    jsonb_build_object(
                                        'type', 'text',
                                        'text', 'Atendimento ' || g || ' do cliente sobre ' ||
                                        CASE
                                            WHEN g % 997 = 0 THEN 'falha na emissão de DANFE'
                                            WHEN g % 331 = 0 THEN 'evolução no relatório financeiro'
                                            ELSE 'suporte geral e orientação'
                                        END || '.'
                                    )
                                )
                            )
                        )
                    ),
                    (ARRAY['DUVIDA','CORRECAO','CORRECAO_URGENTE','EVOLUCAO',
                           'EVOLUCAO_URGENTE','DUVIDA','CORRECAO_EMERGENCIAL'])[1 + (g % 7)],
                    NULL, NULL, NULL, 'BACKLOG',
                    CASE WHEN g % 11 = 0 THEN 'CANCELLED' ELSE 'BACKLOG' END,
                    :user_id,
                    now() - (g % 730) * interval '1 day',
                    now() - (g % 30) * interval '1 hour',
                    NULL, NULL,
                    CASE WHEN g % 11 = 0 THEN now() ELSE NULL END,
                    CASE WHEN g % 11 = 0 THEN :user_id ELSE NULL END,
                    CASE WHEN g % 11 = 0 THEN 'Cancelado no benchmark.' ELSE NULL END
                FROM generate_series(1, :rows) g
                """
            ),
            {"user_id": user_id, "rows": rows},
        )
        db.commit()
        db.execute(text("ANALYZE"))


QUERIES: dict[str, str] = {
    "rapida: descricao seletiva (DANFE)": """
        SELECT t.id, t.number, t.requester, t.label, t.status, t.location,
               t.description_text, t.created_at, t.updated_at, t.completed_at,
               t.cancelled_at, c.id, c.legal_name, c.trade_name, c.cnpj,
               u.id, u.name, u.email, s.id, s.name, s.status
        FROM tickets t
        JOIN clients c ON c.id = t.client_id
        LEFT JOIN users u ON u.id = t.assignee_id
        LEFT JOIN sprints s ON s.id = t.sprint_id
        WHERE t.id IN (
            SELECT id FROM tickets
            WHERE number ILIKE '%danfe%'
               OR kanzen_unaccent(lower(requester)) LIKE kanzen_unaccent(lower('%danfe%'))
               OR kanzen_unaccent(lower(description_text))
                  LIKE kanzen_unaccent(lower('%danfe%'))
            UNION
            SELECT t2.id FROM tickets t2 JOIN clients c2 ON c2.id = t2.client_id
            WHERE kanzen_unaccent(lower(c2.legal_name))
                  LIKE kanzen_unaccent(lower('%danfe%'))
               OR kanzen_unaccent(lower(c2.trade_name))
                  LIKE kanzen_unaccent(lower('%danfe%'))
        )
        ORDER BY t.updated_at DESC, t.id ASC
        LIMIT 8
    """,
    "rapida: numero parcial": """
        SELECT t.id, t.number, c.legal_name
        FROM tickets t JOIN clients c ON c.id = t.client_id
        WHERE t.id IN (
            SELECT id FROM tickets
            WHERE number ILIKE '%00123%'
               OR kanzen_unaccent(lower(requester)) LIKE kanzen_unaccent(lower('%00123%'))
               OR kanzen_unaccent(lower(description_text))
                  LIKE kanzen_unaccent(lower('%00123%'))
            UNION
            SELECT t2.id FROM tickets t2 JOIN clients c2 ON c2.id = t2.client_id
            WHERE kanzen_unaccent(lower(c2.legal_name))
                  LIKE kanzen_unaccent(lower('%00123%'))
               OR kanzen_unaccent(lower(c2.trade_name))
                  LIKE kanzen_unaccent(lower('%00123%'))
        )
        ORDER BY t.updated_at DESC, t.id ASC
        LIMIT 8
    """,
    "avancada: cliente + etiqueta + periodo": """
        SELECT t.id, t.number, t.created_at
        FROM tickets t JOIN clients c ON c.id = t.client_id
        WHERE c.legal_name ILIKE '%Comércio%'
          AND t.label = 'DUVIDA'
          AND t.created_at >= now() - interval '365 days'
          AND t.created_at < now()
        ORDER BY t.created_at DESC, t.id ASC
        LIMIT 20
    """,
    "avancada: situacao + periodo de conclusao": """
        SELECT t.id, t.number, t.status
        FROM tickets t JOIN clients c ON c.id = t.client_id
        WHERE t.status = 'CANCELLED'
          AND t.created_at >= now() - interval '730 days'
        ORDER BY t.created_at DESC, t.id ASC
        LIMIT 20
    """,
}


def _summarize_plan(plan: dict) -> str:
    nodes: list[str] = []

    def walk(node: dict) -> None:
        node_type = node.get("Node Type", "?")
        relation = node.get("Relation Name")
        index = node.get("Index Name")
        label = node_type
        if relation:
            label += f"({relation})"
        if index:
            label += f"[{index}]"
        nodes.append(label)
        for child in node.get("Plans", []):
            walk(child)

    walk(plan["Plan"])
    return " -> ".join(nodes)


def _run_explain(db: object, name: str, sql: str) -> dict:
    from sqlalchemy import text

    row = db.execute(  # type: ignore[attr-defined]
        text(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql}")
    ).scalar_one()
    result = row[0] if isinstance(row, list) else json.loads(row)
    print(f"\n{name}")
    print(
        f"  execução: {result['Execution Time']:.2f} ms | "
        f"planejamento: {result['Planning Time']:.2f} ms"
    )
    print(f"  plano: {_summarize_plan(result)}")
    return result


def _time_service(label: str, iterations: int, function: Callable[[], object]) -> None:
    samples: list[float] = []
    for _ in range(iterations):
        started = time.perf_counter()
        function()
        samples.append((time.perf_counter() - started) * 1000)
    samples.sort()
    p50 = samples[len(samples) // 2]
    p95 = samples[min(len(samples) - 1, int(len(samples) * 0.95))]
    print(f"{label}: p50={p50:.2f} ms p95={p95:.2f} ms (n={iterations})")


def _run_service_benchmarks() -> None:
    from app.db.session import SessionLocal
    from app.services import ticket_service

    with SessionLocal() as db:
        _time_service(
            "serviço quick_search('danfe')",
            30,
            lambda: ticket_service.quick_search(db, term="danfe"),
        )
        _time_service(
            "serviço list_tickets(search='relatório financeiro')",
            30,
            lambda: ticket_service.list_tickets(
                db, page=1, limit=20, search="relatório financeiro"
            ),
        )
        _time_service(
            "serviço list_tickets(status=CANCELLED, page=1)",
            30,
            lambda: ticket_service.list_tickets(db, page=1, limit=20, status="CANCELLED"),
        )
        for name, sql in QUERIES.items():
            _run_explain(db, name, sql)


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark da pesquisa global.")
    parser.add_argument("--rows", type=int, default=20_000, help="Atendimentos sintéticos.")
    parser.add_argument("--keep", action="store_true", help="Não remover o banco ao final.")
    args = parser.parse_args()

    database_url = os.environ.get("BENCHMARK_DATABASE_URL", DEFAULT_URL)
    os.environ["DATABASE_URL"] = database_url
    os.environ["ENVIRONMENT"] = "test"
    os.environ["SECRET_KEY"] = "benchmark-secret-key-0123456789abcdef0123456789"
    os.environ["ATTACHMENTS_DIR"] = "/tmp/kanzen-benchmark-attachments"

    from sqlalchemy.engine import make_url

    database = make_url(database_url).database or ""
    if not database.endswith("_perf"):
        print(
            f"ERRO: banco de benchmark deve terminar com '_perf' ({database!r}).",
            file=sys.stderr,
        )
        return 1

    print(f"Criando banco de benchmark isolado: {database}")
    _prepare_database()
    print(f"Gerando {args.rows} atendimentos...")
    _seed(args.rows)
    _run_service_benchmarks()

    if args.keep:
        print(f"\nBanco preservado: {database}")
    else:
        _drop_database()
        print(f"\nBanco removido: {database}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
