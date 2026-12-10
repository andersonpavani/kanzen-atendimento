"""Testes de concorrência das operações de Sprint/Kanban.

Usam sessões independentes (threads) contra o PostgreSQL real do banco de
testes. O objetivo é garantir que os locks (`SELECT ... FOR UPDATE`) impeçam
estados inconsistentes: duas Sprints, duas filas, encerramento concorrente,
perda de reordenação e associação dupla.
"""

from __future__ import annotations

import threading
from uuid import UUID

from factories import add_to_sprint, create_ticket, get_board, make_client, make_sprint
from sqlalchemy import func, select

from app.core.exceptions import ConflictError
from app.db.session import SessionLocal
from app.models.sprint import Sprint, SprintStatus
from app.models.sprint_event import SprintEvent
from app.models.ticket import Ticket, TicketStatus
from app.models.user import User
from app.schemas.ticket import TicketMove, TicketMoveToSprint, TicketUpdate
from app.services import sprint_service, ticket_flow_service, ticket_service


def _run_parallel(workers) -> tuple[list[object], list[Exception]]:
    barrier = threading.Barrier(len(workers))
    results: list[object] = []
    errors: list[Exception] = []
    lock = threading.Lock()

    def wrapper(fn):
        def inner():
            session = SessionLocal()
            try:
                barrier.wait(timeout=10)
                value = fn(session)
                with lock:
                    results.append(value)
            except Exception as exc:  # noqa: BLE001 - resultado esperado do teste
                with lock:
                    errors.append(exc)
            finally:
                session.close()

        return inner

    threads = [threading.Thread(target=wrapper(worker)) for worker in workers]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=20)
    assert all(not thread.is_alive() for thread in threads)
    return results, errors


def _user(session, user_id: str) -> User:
    user = session.get(User, UUID(user_id))
    assert user is not None
    return user


def _setup(client, headers):
    client_id = make_client(client, headers)
    sprint = make_sprint(client, headers)
    ticket = create_ticket(client, headers, client_id)
    return sprint, ticket


def test_concurrent_close_only_one_succeeds(client, admin_token, bearer):
    headers = bearer(admin_token)
    me = client.get("/api/v1/auth/me", headers=headers).json()
    sprint = make_sprint(client, headers, name="Fechamento concorrente")

    def close(session):
        return sprint_service.close_sprint(session, UUID(sprint["id"]), _user(session, me["id"]))

    results, errors = _run_parallel([close, close])

    assert len(results) == 1
    assert len(errors) == 1
    assert isinstance(errors[0], ConflictError)

    session = SessionLocal()
    try:
        stored = session.get(Sprint, UUID(sprint["id"]))
        assert stored.status == SprintStatus.CLOSED
        closed_events = session.scalar(
            select(func.count())
            .select_from(SprintEvent)
            .where(SprintEvent.event_type == "SPRINT_CLOSED")
        )
        assert closed_events == 1
    finally:
        session.close()


def test_concurrent_move_to_sprint_and_close_never_leaves_pending_card(client, admin_token, bearer):
    headers = bearer(admin_token)
    me = client.get("/api/v1/auth/me", headers=headers).json()
    sprint = make_sprint(client, headers, name="Sprint em disputa")
    client_id = make_client(client, headers)
    ticket = create_ticket(client, headers, client_id)

    def add(session):
        return ticket_flow_service.move_to_sprint(
            session,
            UUID(ticket["id"]),
            TicketMoveToSprint(sprint_id=UUID(sprint["id"])),
            _user(session, me["id"]),
        )

    def close(session):
        return sprint_service.close_sprint(session, UUID(sprint["id"]), _user(session, me["id"]))

    results, errors = _run_parallel([add, close])
    assert len(results) == 1
    assert len(errors) == 1
    assert isinstance(errors[0], ConflictError)

    session = SessionLocal()
    try:
        stored = session.get(Sprint, UUID(sprint["id"]))
        stored_ticket = session.get(Ticket, UUID(ticket["id"]))
        if stored.status == SprintStatus.CLOSED:
            assert stored_ticket.sprint_id is None
        else:
            assert stored_ticket.sprint_id == stored.id
            assert stored_ticket.status == TicketStatus.TODO
    finally:
        session.close()


def test_concurrent_move_to_two_sprints_keeps_single_association(client, admin_token, bearer):
    headers = bearer(admin_token)
    me = client.get("/api/v1/auth/me", headers=headers).json()
    first = make_sprint(client, headers, name="Destino A")
    second = make_sprint(client, headers, name="Destino B")
    client_id = make_client(client, headers)
    ticket = create_ticket(client, headers, client_id)

    def move_to(sprint_id):
        def inner(session):
            return ticket_flow_service.move_to_sprint(
                session,
                UUID(ticket["id"]),
                TicketMoveToSprint(sprint_id=UUID(sprint_id)),
                _user(session, me["id"]),
            )

        return inner

    results, errors = _run_parallel([move_to(first["id"]), move_to(second["id"])])
    assert len(results) == 1
    assert len(errors) == 1
    assert isinstance(errors[0], ConflictError)

    session = SessionLocal()
    try:
        stored = session.get(Ticket, UUID(ticket["id"]))
        assert stored.sprint_id in {UUID(first["id"]), UUID(second["id"])}
        assert stored.location == "SPRINT"
        assert stored.status == TicketStatus.TODO
    finally:
        session.close()


def test_concurrent_movements_on_same_ticket_are_serialized(client, admin_token, bearer):
    headers = bearer(admin_token)
    me = client.get("/api/v1/auth/me", headers=headers).json()
    sprint, ticket = _setup(client, headers)
    add_to_sprint(client, headers, ticket["id"], sprint["id"])

    def move(status, assignee_id=None):
        def inner(session):
            return ticket_flow_service.move_ticket(
                session,
                UUID(ticket["id"]),
                TicketMove(target_status=status, assignee_id=assignee_id),
                _user(session, me["id"]),
            )

        return inner

    results, errors = _run_parallel(
        [
            move(TicketStatus.IN_PROGRESS, UUID(me["id"])),
            move(TicketStatus.BLOCKED),
        ]
    )
    assert not errors
    assert len(results) == 2

    session = SessionLocal()
    try:
        stored = session.get(Ticket, UUID(ticket["id"]))
        assert stored.sprint_id == UUID(sprint["id"])
        assert stored.status in {TicketStatus.IN_PROGRESS, TicketStatus.BLOCKED}

        from app.models.ticket_event import TicketEvent

        events = list(
            session.scalars(
                select(TicketEvent)
                .where(
                    TicketEvent.ticket_id == UUID(ticket["id"]),
                    TicketEvent.event_type == "TICKET_MOVED",
                )
                .order_by(TicketEvent.created_at.asc())
            ).all()
        )
        assert len(events) == 2
        # A segunda movimentação enxerga o estado deixado pela primeira.
        assert events[1].old_status == events[0].new_status
    finally:
        session.close()


def test_concurrent_assignment_and_move_do_not_lose_update(
    client, admin_token, operator_token, bearer
):
    headers = bearer(admin_token)
    me = client.get("/api/v1/auth/me", headers=headers).json()
    operator = client.get("/api/v1/auth/me", headers=bearer(operator_token)).json()
    sprint, ticket = _setup(client, headers)
    add_to_sprint(client, headers, ticket["id"], sprint["id"])

    payload = TicketUpdate(
        client_id=UUID(ticket["client"]["id"]),
        requester=ticket["requester"],
        description=ticket["description"],
        label=ticket["label"],
        assignee_id=UUID(operator["id"]),
    )

    def assign(session):
        return ticket_service.update_ticket(
            session, UUID(ticket["id"]), payload, _user(session, me["id"])
        )

    def move(session):
        return ticket_flow_service.move_ticket(
            session,
            UUID(ticket["id"]),
            TicketMove(target_status=TicketStatus.BLOCKED),
            _user(session, me["id"]),
        )

    results, errors = _run_parallel([assign, move])
    assert not errors
    assert len(results) == 2

    session = SessionLocal()
    try:
        stored = session.get(Ticket, UUID(ticket["id"]))
        assert stored.status == TicketStatus.BLOCKED
        assert stored.assignee_id == UUID(operator["id"])
    finally:
        session.close()


def test_concurrent_reorder_keeps_unique_positions(client, admin_token, bearer):
    headers = bearer(admin_token)
    me = client.get("/api/v1/auth/me", headers=headers).json()
    client_id = make_client(client, headers)
    sprint = make_sprint(client, headers)
    tickets = [create_ticket(client, headers, client_id) for _ in range(3)]
    for ticket in tickets:
        add_to_sprint(client, headers, ticket["id"], sprint["id"])

    def reorder(ticket_id, before_id=None, after_id=None):
        def inner(session):
            return ticket_flow_service.move_ticket(
                session,
                UUID(ticket_id),
                TicketMove(
                    target_status=TicketStatus.TODO,
                    before_ticket_id=UUID(before_id) if before_id else None,
                    after_ticket_id=UUID(after_id) if after_id else None,
                ),
                _user(session, me["id"]),
            )

        return inner

    results, errors = _run_parallel(
        [
            reorder(tickets[0]["id"], after_id=tickets[1]["id"]),
            reorder(tickets[2]["id"], before_id=tickets[1]["id"]),
        ]
    )
    assert not errors
    assert len(results) == 2

    board = get_board(client, headers, sprint["id"])
    todo = next(column for column in board["columns"] if column["status"] == "TODO")["tickets"]
    assert len(todo) == 3
    positions = [item["board_position"] for item in todo]
    assert positions == sorted(positions)
    assert len(set(positions)) == 3
