#!/usr/bin/env python3
"""Teste de carga proporcional ao uso interno da Kanzen (Fase 5).

Cria clientes/atendimentos, move cards no Kanban, cria comentários e consulta o
quadro com concorrência configurável. Deve ser executado contra um ambiente
ISOLADO (banco/volume descartáveis), nunca contra produção.

Uso:
    python scripts/load_test.py --base-url http://127.0.0.1:8010 \
        --email admin@kanzen.dev --password '...' --tickets 40 --concurrency 8

O script imprime latências p50/p95/p99, throughput e erros; não define metas
artificiais de aprovação.
"""

from __future__ import annotations

import argparse
import json
import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from functools import partial

import httpx

DESCRIPTION = {
    "type": "doc",
    "content": [
        {
            "type": "paragraph",
            "content": [{"type": "text", "text": "Carga sintética da Fase 5."}],
        }
    ],
}


@dataclass
class Metrics:
    latencies: dict[str, list[float]] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def record(self, operation: str, seconds: float) -> None:
        with self.lock:
            self.latencies.setdefault(operation, []).append(seconds)

    def error(self, message: str) -> None:
        with self.lock:
            if len(self.errors) < 50:
                self.errors.append(message)


def valid_cnpj(seed: int) -> str:
    """Gera um CNPJ com dígitos verificadores válidos a partir de um número."""
    base = f"{seed % 10**12:012d}"
    weights1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    weights2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]

    def digit(value: str, weights: list[int]) -> int:
        total = sum(int(d) * w for d, w in zip(value, weights, strict=True))
        remainder = total % 11
        return 0 if remainder < 2 else 11 - remainder

    first = digit(base, weights1)
    second = digit(base + str(first), weights2)
    return f"{base}{first}{second}"


def timed(metrics: Metrics, operation: str, call) -> httpx.Response:
    started = time.perf_counter()
    try:
        response = call()
    except Exception as exc:  # noqa: BLE001 - relatório de carga
        metrics.error(f"{operation}: {type(exc).__name__}: {exc}")
        raise
    finally:
        metrics.record(operation, time.perf_counter() - started)
    if response.status_code >= 400:
        metrics.error(f"{operation}: HTTP {response.status_code} {response.text[:160]}")
    return response


def worker(
    base_url: str,
    token: str,
    user_id: str,
    client_id: str,
    sprint_id: str,
    worker_id: int,
    count: int,
    metrics: Metrics,
) -> None:
    headers = {"Authorization": f"Bearer {token}"}
    with httpx.Client(base_url=base_url, headers=headers, timeout=30.0) as http:
        for index in range(count):
            sequence = worker_id * count + index
            created = timed(
                metrics,
                "create_ticket",
                partial(
                    http.post,
                    "/api/v1/tickets",
                    json={
                        "client_id": client_id,
                        "requester": f"Carga {worker_id}-{index}",
                        "description": DESCRIPTION,
                        "label": "DUVIDA",
                    },
                ),
            )
            if created.status_code != 201:
                continue
            ticket_id = created.json()["id"]

            timed(
                metrics,
                "move_to_sprint",
                partial(
                    http.post,
                    f"/api/v1/tickets/{ticket_id}/move-to-sprint",
                    json={"sprint_id": sprint_id},
                ),
            )
            timed(
                metrics,
                "move_to_in_progress",
                partial(
                    http.post,
                    f"/api/v1/tickets/{ticket_id}/move",
                    json={"target_status": "IN_PROGRESS", "assignee_id": user_id},
                ),
            )
            timed(
                metrics,
                "comment",
                partial(
                    http.post,
                    f"/api/v1/tickets/{ticket_id}/comments",
                    json={"content": f"Comentário de carga {sequence}."},
                ),
            )
            if sequence % 5 == 0:
                timed(
                    metrics,
                    "search",
                    partial(
                        http.get,
                        "/api/v1/tickets",
                        params={"search": "Carga", "limit": 20},
                    ),
                )
                timed(
                    metrics,
                    "board",
                    partial(http.get, f"/api/v1/sprints/{sprint_id}/board"),
                )


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, round((pct / 100) * (len(ordered) - 1)))
    return ordered[index]


def main() -> int:
    parser = argparse.ArgumentParser(description="Teste de carga da Kanzen")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--tickets", type=int, default=40)
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--seed", type=int, default=int(time.time()))
    args = parser.parse_args()

    if args.tickets < 1 or args.concurrency < 1:
        parser.error("--tickets e --concurrency devem ser >= 1")

    metrics = Metrics()
    with httpx.Client(base_url=args.base_url, timeout=30.0) as http:
        login = http.post(
            "/api/v1/auth/login",
            json={"email": args.email, "password": args.password},
        )
        login.raise_for_status()
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        me = http.get("/api/v1/auth/me", headers=headers)
        me.raise_for_status()
        user_id = me.json()["id"]

        client_response = http.post(
            "/api/v1/clients",
            headers=headers,
            json={
                "legal_name": f"Cliente Carga {args.seed}",
                "trade_name": "Carga",
                "cnpj": valid_cnpj(args.seed),
            },
        )
        client_response.raise_for_status()
        client_id = client_response.json()["id"]

        sprint_response = http.post(
            "/api/v1/sprints",
            headers=headers,
            json={"name": f"Carga {args.seed}", "description": "Sprint de teste de carga."},
        )
        sprint_response.raise_for_status()
        sprint_id = sprint_response.json()["id"]

    per_worker = [args.tickets // args.concurrency] * args.concurrency
    for index in range(args.tickets % args.concurrency):
        per_worker[index] += 1

    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.concurrency) as executor:
        futures = [
            executor.submit(
                worker,
                args.base_url,
                token,
                user_id,
                client_id,
                sprint_id,
                worker_id,
                count,
                metrics,
            )
            for worker_id, count in enumerate(per_worker)
            if count
        ]
        for future in futures:
            future.result()
    elapsed = time.perf_counter() - started

    summary: dict[str, object] = {
        "tickets": args.tickets,
        "concurrency": args.concurrency,
        "elapsed_seconds": round(elapsed, 3),
        "tickets_per_second": round(args.tickets / elapsed, 2) if elapsed else 0,
        "errors": len(metrics.errors),
        "sample_errors": metrics.errors[:10],
        "operations": {},
    }
    operations = summary["operations"]
    assert isinstance(operations, dict)
    for operation, values in sorted(metrics.latencies.items()):
        operations[operation] = {
            "count": len(values),
            "p50_ms": round(percentile(values, 50) * 1000, 2),
            "p95_ms": round(percentile(values, 95) * 1000, 2),
            "p99_ms": round(percentile(values, 99) * 1000, 2),
            "max_ms": round(max(values) * 1000, 2),
            "mean_ms": round(statistics.fmean(values) * 1000, 2),
        }

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 1 if metrics.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
