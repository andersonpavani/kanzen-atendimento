"""Testes de conclusão, histórico de ciclos e reabertura de atendimentos."""

from datetime import UTC, datetime

from factories import (
    add_to_sprint,
    create_ticket,
    error_text,
    get_events,
    make_client,
    make_sprint,
)
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.ticket_completion import TicketCompletion


def _setup(client, headers, *, assignee_id=None):
    client_id = make_client(client, headers)
    sprint = make_sprint(client, headers)
    ticket = create_ticket(client, headers, client_id, assignee_id=assignee_id)
    add_to_sprint(client, headers, ticket["id"], sprint["id"])
    return sprint, ticket


def _completions(ticket_id: str) -> list[TicketCompletion]:
    session = SessionLocal()
    try:
        return list(
            session.scalars(
                select(TicketCompletion)
                .where(TicketCompletion.ticket_id == ticket_id)
                .order_by(TicketCompletion.cycle_number)
            ).all()
        )
    finally:
        session.close()


def test_complete_registers_backend_date_and_user(client, admin_token, bearer):
    headers = bearer(admin_token)
    me = client.get("/api/v1/auth/me", headers=headers).json()
    _, ticket = _setup(client, headers)

    before = datetime.now(UTC)
    response = client.post(f"/api/v1/tickets/{ticket['id']}/complete", json={}, headers=headers)
    after = datetime.now(UTC)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "COMPLETED"
    assert body["completed_by"]["id"] == me["id"]
    completed_at = datetime.fromisoformat(body["completed_at"])
    assert before <= completed_at <= after

    completions = _completions(ticket["id"])
    assert len(completions) == 1
    assert completions[0].cycle_number == 1
    assert str(completions[0].completed_by_id) == me["id"]
    assert completions[0].reopened_at is None

    events = get_events(client, headers, ticket["id"])
    completed = [item for item in events if item["event_type"] == "TICKET_COMPLETED"]
    assert len(completed) == 1
    assert completed[0]["old_status"] == "TODO"
    assert completed[0]["new_status"] == "COMPLETED"


def test_completion_ignores_frontend_dates(client, admin_token, bearer):
    headers = bearer(admin_token)
    _, ticket = _setup(client, headers)
    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/complete",
        json={
            "completed_at": "1999-01-01T00:00:00Z",
            "completed_by_id": "00000000-0000-0000-0000-000000000000",
        },
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert not response.json()["completed_at"].startswith("1999")


def test_cannot_complete_twice(client, admin_token, bearer):
    headers = bearer(admin_token)
    _, ticket = _setup(client, headers)
    assert (
        client.post(
            f"/api/v1/tickets/{ticket['id']}/complete", json={}, headers=headers
        ).status_code
        == 200
    )

    response = client.post(f"/api/v1/tickets/{ticket['id']}/complete", json={}, headers=headers)
    assert response.status_code == 409
    assert "já está concluído" in error_text(response).lower()
    assert len(_completions(ticket["id"])) == 1


def test_cannot_move_completed_ticket_to_another_queue(client, admin_token, bearer):
    headers = bearer(admin_token)
    _, ticket = _setup(client, headers)
    assert (
        client.post(
            f"/api/v1/tickets/{ticket['id']}/complete", json={}, headers=headers
        ).status_code
        == 200
    )

    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/move",
        json={"target_status": "TODO"},
        headers=headers,
    )
    assert response.status_code == 409
    assert "reabertura" in error_text(response).lower()


def test_reopen_to_backlog_preserves_completion_history(client, admin_token, bearer):
    headers = bearer(admin_token)
    assignee_id = client.get("/api/v1/auth/me", headers=headers).json()["id"]
    _, ticket = _setup(client, headers, assignee_id=assignee_id)
    assert (
        client.post(
            f"/api/v1/tickets/{ticket['id']}/complete", json={}, headers=headers
        ).status_code
        == 200
    )

    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/reopen",
        json={"target": "BACKLOG"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "BACKLOG"
    assert body["location"] == "BACKLOG"
    assert body["sprint"] is None
    assert body["board_position"] is None
    assert body["completed_at"] is None
    assert body["completed_by"] is None
    assert body["assignee"]["id"] == assignee_id

    backlog = client.get("/api/v1/backlog", params={"limit": 100}, headers=headers).json()
    assert [item["id"] for item in backlog["items"]] == [ticket["id"]]

    completions = _completions(ticket["id"])
    assert len(completions) == 1
    assert completions[0].completed_at is not None
    assert completions[0].reopened_at is not None
    assert completions[0].reopen_target_location == "BACKLOG"

    events = get_events(client, headers, ticket["id"])
    reopened = [item for item in events if item["event_type"] == "TICKET_REOPENED"]
    assert len(reopened) == 1
    assert reopened[0]["old_status"] == "COMPLETED"
    assert reopened[0]["new_status"] == "BACKLOG"
    assert reopened[0]["new_location"] == "BACKLOG"


def test_reopen_to_open_sprint_starts_todo(client, admin_token, bearer):
    headers = bearer(admin_token)
    _, ticket = _setup(client, headers)
    assert (
        client.post(
            f"/api/v1/tickets/{ticket['id']}/complete", json={}, headers=headers
        ).status_code
        == 200
    )
    target = make_sprint(client, headers, name="Sprint de reabertura")

    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/reopen",
        json={"target": "SPRINT", "sprint_id": target["id"]},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "TODO"
    assert body["location"] == "SPRINT"
    assert body["sprint"]["id"] == target["id"]
    assert body["board_position"] is not None

    completions = _completions(ticket["id"])
    assert completions[0].reopen_target_location == "SPRINT"
    assert str(completions[0].reopen_target_sprint_id) == target["id"]


def test_reopen_to_closed_sprint_is_blocked(client, admin_token, bearer):
    headers = bearer(admin_token)
    _, ticket = _setup(client, headers)
    assert (
        client.post(
            f"/api/v1/tickets/{ticket['id']}/complete", json={}, headers=headers
        ).status_code
        == 200
    )
    closed = make_sprint(client, headers, name="Sprint encerrada")
    assert client.post(f"/api/v1/sprints/{closed['id']}/close", headers=headers).status_code == 200

    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/reopen",
        json={"target": "SPRINT", "sprint_id": closed["id"]},
        headers=headers,
    )
    assert response.status_code == 409
    assert "encerrada" in error_text(response).lower()
    assert (
        client.get(f"/api/v1/tickets/{ticket['id']}", headers=headers).json()["status"]
        == "COMPLETED"
    )


def test_reopen_requires_sprint_for_sprint_target(client, admin_token, bearer):
    headers = bearer(admin_token)
    _, ticket = _setup(client, headers)
    assert (
        client.post(
            f"/api/v1/tickets/{ticket['id']}/complete", json={}, headers=headers
        ).status_code
        == 200
    )

    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/reopen",
        json={"target": "SPRINT"},
        headers=headers,
    )
    assert response.status_code == 422


def test_reopen_non_completed_ticket_is_rejected(client, admin_token, bearer):
    headers = bearer(admin_token)
    _, ticket = _setup(client, headers)
    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/reopen",
        json={"target": "BACKLOG"},
        headers=headers,
    )
    assert response.status_code == 409
    assert "concluídos" in error_text(response).lower()


def test_cannot_complete_ticket_in_backlog_after_reopen(client, admin_token, bearer):
    headers = bearer(admin_token)
    _, ticket = _setup(client, headers)

    assert (
        client.post(
            f"/api/v1/tickets/{ticket['id']}/complete", json={}, headers=headers
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/tickets/{ticket['id']}/reopen",
            json={"target": "BACKLOG"},
            headers=headers,
        ).status_code
        == 200
    )

    response = client.post(f"/api/v1/tickets/{ticket['id']}/complete", json={}, headers=headers)
    assert response.status_code == 409
    assert "sprint" in error_text(response).lower()

    # O histórico do primeiro ciclo continua intacto.
    completions = _completions(ticket["id"])
    assert len(completions) == 1
    assert completions[0].reopened_at is not None
    events = get_events(client, headers, ticket["id"])
    assert [item["event_type"] for item in events].count("TICKET_COMPLETED") == 1
    assert [item["event_type"] for item in events].count("TICKET_REOPENED") == 1


def test_new_completion_after_reopen_in_sprint_creates_second_cycle(client, admin_token, bearer):
    headers = bearer(admin_token)
    _, ticket = _setup(client, headers)
    assert (
        client.post(
            f"/api/v1/tickets/{ticket['id']}/complete", json={}, headers=headers
        ).status_code
        == 200
    )

    target = make_sprint(client, headers, name="Sprint do segundo ciclo")
    assert (
        client.post(
            f"/api/v1/tickets/{ticket['id']}/reopen",
            json={"target": "SPRINT", "sprint_id": target["id"]},
            headers=headers,
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/tickets/{ticket['id']}/complete", json={}, headers=headers
        ).status_code
        == 200
    )

    completions = _completions(ticket["id"])
    assert [item.cycle_number for item in completions] == [1, 2]
    assert completions[0].reopened_at is not None
    assert completions[1].reopened_at is None
    assert str(completions[1].sprint_id) == target["id"]


def test_operator_can_complete_and_reopen(client, operator_token, admin_token, bearer):
    admin = bearer(admin_token)
    _, ticket = _setup(client, admin)
    operator = bearer(operator_token)

    completed = client.post(f"/api/v1/tickets/{ticket['id']}/complete", json={}, headers=operator)
    assert completed.status_code == 200, completed.text
    assert completed.json()["status"] == "COMPLETED"

    reopened = client.post(
        f"/api/v1/tickets/{ticket['id']}/reopen",
        json={"target": "BACKLOG"},
        headers=operator,
    )
    assert reopened.status_code == 200, reopened.text
    assert reopened.json()["status"] == "BACKLOG"


def test_cancelled_ticket_cannot_be_completed_or_reopened(client, admin_token, bearer):
    headers = bearer(admin_token)
    _, ticket = _setup(client, headers)
    assert (
        client.post(
            f"/api/v1/tickets/{ticket['id']}/cancel",
            json={"reason": "Cancelado antes da conclusão."},
            headers=headers,
        ).status_code
        == 200
    )

    completed = client.post(f"/api/v1/tickets/{ticket['id']}/complete", json={}, headers=headers)
    assert completed.status_code == 409
    reopened = client.post(
        f"/api/v1/tickets/{ticket['id']}/reopen",
        json={"target": "BACKLOG"},
        headers=headers,
    )
    assert reopened.status_code == 409


def test_cancelled_ticket_can_leave_sprint_to_allow_close(client, admin_token, bearer):
    headers = bearer(admin_token)
    sprint, ticket = _setup(client, headers)
    assert (
        client.post(
            f"/api/v1/tickets/{ticket['id']}/cancel",
            json={"reason": "Cancelado dentro da sprint."},
            headers=headers,
        ).status_code
        == 200
    )

    response = client.post(f"/api/v1/tickets/{ticket['id']}/move-to-backlog", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "CANCELLED"
    assert body["location"] == "BACKLOG"
    assert body["sprint"] is None

    # Continua fora do backlog ativo e não aparece como pendência da Sprint.
    backlog = client.get("/api/v1/backlog", params={"limit": 100}, headers=headers).json()
    assert backlog["items"] == []
    assert client.post(f"/api/v1/sprints/{sprint['id']}/close", headers=headers).status_code == 200
