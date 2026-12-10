"""Testes das regras de Sprints (CRUD, permissões, encerramento e exclusão)."""

from factories import (
    add_to_sprint,
    create_ticket,
    error_text,
    make_client,
    make_sprint,
)
from sqlalchemy import func, select

from app.db.session import SessionLocal
from app.models.sprint_event import SprintEvent


def test_admin_creates_sprint(client, admin_token, bearer):
    headers = bearer(admin_token)
    response = client.post(
        "/api/v1/sprints",
        json={"name": "  Sprint 1  ", "description": "  Primeira sprint  "},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["name"] == "Sprint 1"
    assert body["description"] == "Primeira sprint"
    assert body["status"] == "OPEN"
    assert body["created_by"]["email"] == "admin@kanzen.dev"
    assert body["tickets_count"] == 0
    assert body["completed_tickets_count"] == 0
    assert body["closed_at"] is None


def test_operator_cannot_create_sprint(client, operator_token, bearer):
    response = client.post(
        "/api/v1/sprints", json={"name": "Sprint do operador"}, headers=bearer(operator_token)
    )
    assert response.status_code == 403
    assert "administradores" in error_text(response).lower()


def test_operator_can_list_and_view_sprint(client, operator_token, admin_token, bearer):
    admin = bearer(admin_token)
    sprint = make_sprint(client, admin, name="Visível ao operador")

    operator = bearer(operator_token)
    listed = client.get("/api/v1/sprints", headers=operator)
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()["items"]] == [sprint["id"]]

    detail = client.get(f"/api/v1/sprints/{sprint['id']}", headers=operator)
    assert detail.status_code == 200
    assert detail.json()["name"] == "Visível ao operador"


def test_multiple_open_sprints(client, admin_token, bearer):
    headers = bearer(admin_token)
    first = make_sprint(client, headers, name="Sprint A")
    second = make_sprint(client, headers, name="Sprint B")

    open_sprints = client.get("/api/v1/sprints", params={"status": "OPEN"}, headers=headers).json()[
        "items"
    ]
    assert {item["id"] for item in open_sprints} == {first["id"], second["id"]}


def test_update_open_sprint_and_audit(client, admin_token, bearer):
    headers = bearer(admin_token)
    sprint = make_sprint(client, headers, name="Nome antigo", description="Descrição antiga")

    response = client.put(
        f"/api/v1/sprints/{sprint['id']}",
        json={"name": "Nome novo", "description": "Descrição nova"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["name"] == "Nome novo"
    assert body["description"] == "Descrição nova"

    events = client.get(f"/api/v1/sprints/{sprint['id']}/events", headers=headers).json()["items"]
    assert [event["event_type"] for event in events] == [
        "SPRINT_CREATED",
        "SPRINT_UPDATED",
    ]
    assert events[1]["old_values"]["name"] == "Nome antigo"
    assert events[1]["new_values"]["name"] == "Nome novo"


def test_operator_cannot_update_close_or_delete_sprint(client, operator_token, admin_token, bearer):
    admin = bearer(admin_token)
    sprint = make_sprint(client, admin, name="Somente leitura")
    operator = bearer(operator_token)

    assert (
        client.put(
            f"/api/v1/sprints/{sprint['id']}",
            json={"name": "Tentativa", "description": None},
            headers=operator,
        ).status_code
        == 403
    )
    assert client.post(f"/api/v1/sprints/{sprint['id']}/close", headers=operator).status_code == 403
    assert client.delete(f"/api/v1/sprints/{sprint['id']}", headers=operator).status_code == 403


def test_cannot_update_closed_sprint(client, admin_token, bearer):
    headers = bearer(admin_token)
    sprint = make_sprint(client, headers)
    assert client.post(f"/api/v1/sprints/{sprint['id']}/close", headers=headers).status_code == 200

    response = client.put(
        f"/api/v1/sprints/{sprint['id']}",
        json={"name": "Alteração proibida", "description": None},
        headers=headers,
    )
    assert response.status_code == 409
    assert "encerrada" in error_text(response).lower()


def test_close_sprint_without_pending_tickets(client, admin_token, bearer):
    headers = bearer(admin_token)
    sprint = make_sprint(client, headers)

    response = client.post(f"/api/v1/sprints/{sprint['id']}/close", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "CLOSED"
    assert body["closed_at"] is not None
    assert body["closed_by"]["email"] == "admin@kanzen.dev"

    events = client.get(f"/api/v1/sprints/{sprint['id']}/events", headers=headers).json()["items"]
    assert events[-1]["event_type"] == "SPRINT_CLOSED"


def test_cannot_close_sprint_with_unfinished_ticket(client, admin_token, bearer):
    headers = bearer(admin_token)
    client_id = make_client(client, headers)
    ticket = create_ticket(client, headers, client_id)
    sprint = make_sprint(client, headers)
    add_to_sprint(client, headers, ticket["id"], sprint["id"])

    response = client.post(f"/api/v1/sprints/{sprint['id']}/close", headers=headers)
    assert response.status_code == 409
    body = response.json()
    assert "não pode ser encerrada" in body["detail"].lower()
    assert body["pending_tickets"][0]["number"] == ticket["number"]
    assert body["pending_tickets"][0]["status"] == "TODO"

    # A Sprint continua aberta.
    assert client.get(f"/api/v1/sprints/{sprint['id']}", headers=headers).json()["status"] == "OPEN"


def test_cannot_close_sprint_with_cancelled_ticket(client, admin_token, bearer):
    headers = bearer(admin_token)
    client_id = make_client(client, headers)
    ticket = create_ticket(client, headers, client_id)
    sprint = make_sprint(client, headers)
    add_to_sprint(client, headers, ticket["id"], sprint["id"])

    assert (
        client.post(
            f"/api/v1/tickets/{ticket['id']}/cancel",
            json={"reason": "Cancelado para o teste de encerramento."},
            headers=headers,
        ).status_code
        == 200
    )

    response = client.post(f"/api/v1/sprints/{sprint['id']}/close", headers=headers)
    assert response.status_code == 409
    assert response.json()["pending_tickets"][0]["status"] == "CANCELLED"


def test_close_sprint_after_ticket_completed(client, admin_token, bearer):
    headers = bearer(admin_token)
    client_id = make_client(client, headers)
    ticket = create_ticket(client, headers, client_id)
    sprint = make_sprint(client, headers)
    add_to_sprint(client, headers, ticket["id"], sprint["id"])

    completed = client.post(f"/api/v1/tickets/{ticket['id']}/complete", json={}, headers=headers)
    assert completed.status_code == 200, completed.text
    assert completed.json()["status"] == "COMPLETED"

    response = client.post(f"/api/v1/sprints/{sprint['id']}/close", headers=headers)
    assert response.status_code == 200, response.text

    board = client.get(f"/api/v1/sprints/{sprint['id']}/board", headers=headers)
    assert board.status_code == 200
    body = board.json()
    completed_column = next(column for column in body["columns"] if column["status"] == "COMPLETED")
    assert [item["id"] for item in completed_column["tickets"]] == [ticket["id"]]
    assert body["pending_tickets"] == []
    # O atendimento concluído permanece associado à Sprint encerrada.
    ticket_body = client.get(f"/api/v1/tickets/{ticket['id']}", headers=headers).json()
    assert ticket_body["sprint"]["id"] == sprint["id"]
    assert ticket_body["location"] == "SPRINT"


def test_cannot_cancel_ticket_in_closed_sprint(client, admin_token, bearer):
    headers = bearer(admin_token)
    client_id = make_client(client, headers)
    ticket = create_ticket(client, headers, client_id)
    sprint = make_sprint(client, headers)
    add_to_sprint(client, headers, ticket["id"], sprint["id"])
    assert (
        client.post(
            f"/api/v1/tickets/{ticket['id']}/complete", json={}, headers=headers
        ).status_code
        == 200
    )
    assert client.post(f"/api/v1/sprints/{sprint['id']}/close", headers=headers).status_code == 200

    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/cancel",
        json={"reason": "Tentativa após encerramento."},
        headers=headers,
    )
    assert response.status_code == 409
    assert "encerrada" in error_text(response).lower()
    assert (
        client.get(f"/api/v1/tickets/{ticket['id']}", headers=headers).json()["status"]
        == "COMPLETED"
    )


def test_delete_empty_sprint_and_audit(client, admin_token, bearer):
    headers = bearer(admin_token)
    sprint = make_sprint(client, headers, name="Sprint descartável")

    response = client.delete(f"/api/v1/sprints/{sprint['id']}", headers=headers)
    assert response.status_code == 204
    assert client.get(f"/api/v1/sprints/{sprint['id']}", headers=headers).status_code == 404

    session = SessionLocal()
    try:
        event = session.scalar(
            select(SprintEvent).where(SprintEvent.event_type == "SPRINT_DELETED")
        )
        assert event is not None
        assert event.sprint_id is None
        assert event.event_metadata["name"] == "Sprint descartável"
    finally:
        session.close()


def test_cannot_delete_sprint_with_tickets(client, admin_token, bearer):
    headers = bearer(admin_token)
    client_id = make_client(client, headers)
    ticket = create_ticket(client, headers, client_id)
    sprint = make_sprint(client, headers)
    add_to_sprint(client, headers, ticket["id"], sprint["id"])

    response = client.delete(f"/api/v1/sprints/{sprint['id']}", headers=headers)
    assert response.status_code == 409
    assert "não possuir atendimentos" in error_text(response).lower()


def test_sprint_counts(client, admin_token, bearer):
    headers = bearer(admin_token)
    client_id = make_client(client, headers)
    sprint = make_sprint(client, headers)

    first = create_ticket(client, headers, client_id)
    second = create_ticket(client, headers, client_id)
    add_to_sprint(client, headers, first["id"], sprint["id"])
    add_to_sprint(client, headers, second["id"], sprint["id"])
    assert (
        client.post(f"/api/v1/tickets/{first['id']}/complete", json={}, headers=headers).status_code
        == 200
    )

    body = client.get(f"/api/v1/sprints/{sprint['id']}", headers=headers).json()
    assert body["tickets_count"] == 2
    assert body["completed_tickets_count"] == 1


def test_closed_sprint_cannot_receive_ticket(client, admin_token, bearer):
    headers = bearer(admin_token)
    client_id = make_client(client, headers)
    sprint = make_sprint(client, headers)
    assert client.post(f"/api/v1/sprints/{sprint['id']}/close", headers=headers).status_code == 200

    ticket = create_ticket(client, headers, client_id)
    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/move-to-sprint",
        json={"sprint_id": sprint["id"]},
        headers=headers,
    )
    assert response.status_code == 409
    assert "encerrada" in error_text(response).lower()

    session = SessionLocal()
    try:
        assert session.scalar(select(func.count()).select_from(SprintEvent)) == 2
    finally:
        session.close()
