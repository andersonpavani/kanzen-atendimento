"""Testes da linha do tempo / auditoria de atendimentos."""

from factories import create_ticket, get_events, make_client


def test_ticket_created_event(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    created = create_ticket(client, headers, client_id)

    events = get_events(client, headers, created["id"])
    assert len(events) == 1
    event = events[0]
    assert event["event_type"] == "TICKET_CREATED"
    assert event["user"]["email"] == "operator@kanzen.dev"
    assert event["new_values"]["number"] == created["number"]
    assert event["new_values"]["label"] == "DUVIDA"
    assert event["new_values"]["status"] == "BACKLOG"
    assert event["new_values"]["requester"] == "João da Silva"
    assert event["old_values"] is None
    assert event["created_at"].endswith("Z") or "+" in event["created_at"]


def test_events_are_paginated_and_ordered_chronologically(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    created = create_ticket(client, headers, client_id)

    for requester in ("Ana", "Bruno", "Carla"):
        response = client.put(
            f"/api/v1/tickets/{created['id']}",
            json={
                "client_id": client_id,
                "requester": requester,
                "description": created["description"],
                "label": created["label"],
                "assignee_id": None,
            },
            headers=headers,
        )
        assert response.status_code == 200, response.text

    page = client.get(
        f"/api/v1/tickets/{created['id']}/events",
        params={"page": 1, "limit": 2},
        headers=headers,
    )
    assert page.status_code == 200
    body = page.json()
    assert body["total"] == 4
    assert body["pages"] == 2
    assert len(body["items"]) == 2
    assert [e["event_type"] for e in body["items"]] == ["TICKET_CREATED", "TICKET_UPDATED"]

    all_events = get_events(client, headers, created["id"])
    timestamps = [e["created_at"] for e in all_events]
    assert timestamps == sorted(timestamps), "linha do tempo deve ser cronológica"
    # Ordenação decrescente disponível sob demanda.
    desc = client.get(
        f"/api/v1/tickets/{created['id']}/events",
        params={"order": "desc"},
        headers=headers,
    ).json()["items"]
    assert [e["id"] for e in desc] == [e["id"] for e in reversed(all_events)]


def test_events_have_old_and_new_values(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    created = create_ticket(client, headers, client_id)

    response = client.put(
        f"/api/v1/tickets/{created['id']}",
        json={
            "client_id": client_id,
            "requester": "Nome Antigo",
            "description": created["description"],
            "label": created["label"],
            "assignee_id": None,
        },
        headers=headers,
    )
    assert response.status_code == 200

    events = get_events(client, headers, created["id"])
    updated = [e for e in events if e["event_type"] == "TICKET_UPDATED"]
    assert len(updated) == 1
    assert updated[0]["old_values"]["requester"] == "João da Silva"
    assert updated[0]["new_values"]["requester"] == "Nome Antigo"


def test_events_cannot_be_modified_through_the_api(client, operator_token, bearer):
    """O histórico é imutável: não existe endpoint de edição/exclusão."""
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    created = create_ticket(client, headers, client_id)
    events = get_events(client, headers, created["id"])
    event_id = events[0]["id"]

    # Nenhuma rota de mutação existe para eventos nem para atendimentos.
    allowed = (404, 405, 422)
    put = client.put(f"/api/v1/tickets/events/{event_id}", json={}, headers=headers)
    delete = client.delete(f"/api/v1/tickets/events/{event_id}", headers=headers)
    assert put.status_code in allowed
    assert delete.status_code in allowed
    assert client.delete(f"/api/v1/tickets/{created['id']}", headers=headers).status_code == 405

    # Continua exatamente igual.
    after = get_events(client, headers, created["id"])
    assert after == events


def test_events_of_unknown_ticket(client, operator_token, bearer):
    headers = bearer(operator_token)
    response = client.get(
        "/api/v1/tickets/00000000-0000-0000-0000-000000000000/events", headers=headers
    )
    assert response.status_code == 404


def test_events_require_authentication(client):
    response = client.get("/api/v1/tickets/00000000-0000-0000-0000-000000000000/events")
    assert response.status_code == 401


def test_cancel_and_edit_both_recorded_in_timeline(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    created = create_ticket(client, headers, client_id)

    client.put(
        f"/api/v1/tickets/{created['id']}",
        json={
            "client_id": client_id,
            "requester": created["requester"],
            "description": created["description"],
            "label": "EVOLUCAO",
            "assignee_id": None,
        },
        headers=headers,
    )
    client.post(
        f"/api/v1/tickets/{created['id']}/cancel",
        json={"reason": "Cancelado em teste."},
        headers=headers,
    )

    events = get_events(client, headers, created["id"])
    assert [e["event_type"] for e in events] == [
        "TICKET_CREATED",
        "TICKET_LABEL_CHANGED",
        "TICKET_CANCELLED",
    ]
    # Eventos da mesma transação recebem instantes distintos.
    timestamps = [e["created_at"] for e in events]
    assert len(set(timestamps)) == len(timestamps)
