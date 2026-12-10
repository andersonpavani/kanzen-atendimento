"""Testes da geração de números (sequência anual, unicidade e concorrência)."""

import re
import threading
from datetime import UTC, datetime

from factories import create_ticket, make_client, ticket_payload
from sqlalchemy import func, select

from app.db.session import SessionLocal
from app.models.ticket import Ticket
from app.models.ticket_sequence import TicketSequence
from app.models.user import User
from app.schemas.ticket import TicketCreate
from app.services import ticket_service

CURRENT_YEAR = datetime.now(UTC).year


def _payload(client_id: str) -> TicketCreate:
    return TicketCreate(**ticket_payload(client_id))


def test_number_format(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    body = create_ticket(client, headers, client_id)
    assert re.fullmatch(rf"ATD-{CURRENT_YEAR}-\d{{6}}", body["number"])


def test_numbers_are_sequential(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    numbers = [create_ticket(client, headers, client_id)["number"] for _ in range(3)]
    assert numbers == [
        f"ATD-{CURRENT_YEAR}-000001",
        f"ATD-{CURRENT_YEAR}-000002",
        f"ATD-{CURRENT_YEAR}-000003",
    ]


def test_sequence_is_independent_per_year(db_session):
    """Um novo ano civil inicia em 1 sem afetar os anos anteriores."""
    current_year, current_first = ticket_service.next_sequence_number(db_session)
    db_session.commit()

    other_year = current_year + 1
    _, other_first = ticket_service.next_sequence_number(db_session, year=other_year)
    db_session.commit()
    _, other_second = ticket_service.next_sequence_number(db_session, year=other_year)
    db_session.commit()

    # Ano corrente e ano futuro mantêm contadores independentes.
    assert current_first == 1
    assert other_first == 1
    assert other_second == 2
    assert db_session.get(TicketSequence, current_year).last_number == 1
    assert db_session.get(TicketSequence, other_year).last_number == 2


def test_number_uses_sequence_year(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    body = create_ticket(client, headers, client_id)
    assert body["sequence_year"] == CURRENT_YEAR
    assert body["sequence_number"] == 1


def test_cancelled_ticket_does_not_free_number(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    first = create_ticket(client, headers, client_id)
    client.post(
        f"/api/v1/tickets/{first['id']}/cancel",
        json={"reason": "Cancelado apenas para o teste."},
        headers=headers,
    )

    second = create_ticket(client, headers, client_id)
    assert second["number"] != first["number"]
    assert second["sequence_number"] == 2


def test_sequence_never_decreases(db_session):
    """A sequência nunca é reduzida — números não são reutilizados."""
    _, first = ticket_service.next_sequence_number(db_session)
    db_session.commit()
    _, second = ticket_service.next_sequence_number(db_session)
    db_session.commit()

    assert second == first + 1
    assert db_session.get(TicketSequence, CURRENT_YEAR).last_number == second


def test_concurrent_creation_generates_unique_sequential_numbers(client, operator_token, bearer):
    """10 threads criando atendimentos ao mesmo tempo: sem colisão de números."""
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    user_id = client.get("/api/v1/auth/me", headers=headers).json()["id"]

    total = 10
    results: list[str] = []
    errors: list[Exception] = []
    lock = threading.Lock()

    def worker() -> None:
        session = SessionLocal()
        try:
            creator = session.get(User, user_id)
            ticket = ticket_service.create_ticket(session, _payload(client_id), creator)
            with lock:
                results.append(ticket.number)
        except Exception as exc:  # pragma: no cover - só em falha real
            with lock:
                errors.append(exc)
        finally:
            session.close()

    threads = [threading.Thread(target=worker) for _ in range(total)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert not errors, errors
    assert len(results) == total
    assert len(set(results)) == total, f"Números duplicados: {sorted(results)}"

    expected = [f"ATD-{CURRENT_YEAR}-{n:06d}" for n in range(1, total + 1)]
    assert sorted(results) == expected

    session = SessionLocal()
    try:
        assert session.scalar(select(func.count()).select_from(Ticket)) == total
        assert session.get(TicketSequence, CURRENT_YEAR).last_number == total
    finally:
        session.close()


def test_rollback_does_not_consume_number(client, operator_token, bearer, monkeypatch):
    """Se a gravação da auditoria falhar, nada é persistido (atomicidade)."""
    import pytest

    from app.services import ticket_event_service

    headers = bearer(operator_token)
    client_id = make_client(client, headers)

    def boom(*args, **kwargs):
        raise RuntimeError("falha simulada")

    monkeypatch.setattr(ticket_event_service, "record_event", boom)
    # O TestClient propaga a exceção do servidor; o que importa é que a
    # transação seja revertida por inteiro (atendimento + sequência).
    with pytest.raises(RuntimeError):
        client.post("/api/v1/tickets", json=ticket_payload(client_id), headers=headers)
    monkeypatch.undo()

    session = SessionLocal()
    try:
        assert session.scalar(select(func.count()).select_from(Ticket)) == 0
        sequence = session.get(TicketSequence, CURRENT_YEAR)
        assert sequence is None or sequence.last_number == 0
    finally:
        session.close()

    # O número não foi consumido: o próximo atendimento começa em 1.
    body = create_ticket(client, headers, client_id)
    assert body["number"] == f"ATD-{CURRENT_YEAR}-000001"
