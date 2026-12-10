"""Testes do quadro Kanban, transferências e regras de movimentação."""

from factories import (
    add_to_sprint,
    board_column,
    create_ticket,
    error_text,
    get_board,
    get_events,
    make_client,
    make_sprint,
    move_ticket,
)


def _me(client, headers) -> dict:
    response = client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _setup(client, headers, *, assignee_id=None):
    client_id = make_client(client, headers)
    sprint = make_sprint(client, headers)
    ticket = create_ticket(client, headers, client_id, assignee_id=assignee_id)
    added = add_to_sprint(client, headers, ticket["id"], sprint["id"])
    return client_id, sprint, ticket, added


def test_add_ticket_to_sprint_starts_todo_and_preserves_assignee(client, admin_token, bearer):
    headers = bearer(admin_token)
    assignee_id = _me(client, headers)["id"]
    _, sprint, ticket, added = _setup(client, headers, assignee_id=assignee_id)

    assert added["location"] == "SPRINT"
    assert added["status"] == "TODO"
    assert added["sprint"]["id"] == sprint["id"]
    assert added["sprint"]["name"] == sprint["name"]
    assert added["assignee"]["id"] == assignee_id
    assert added["board_position"] is not None

    board = get_board(client, headers, sprint["id"])
    assert [item["id"] for item in board_column(board, "TODO")] == [ticket["id"]]

    events = get_events(client, headers, ticket["id"])
    event = next(item for item in events if item["event_type"] == "TICKET_ADDED_TO_SPRINT")
    assert event["old_location"] == "BACKLOG"
    assert event["new_location"] == "SPRINT"
    assert event["old_status"] == "BACKLOG"
    assert event["new_status"] == "TODO"
    assert event["target_sprint"]["id"] == sprint["id"]


def test_ticket_cannot_be_added_to_two_sprints(client, admin_token, bearer):
    headers = bearer(admin_token)
    _, sprint, ticket, _ = _setup(client, headers)
    other = make_sprint(client, headers, name="Outra sprint")

    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/move-to-sprint",
        json={"sprint_id": other["id"]},
        headers=headers,
    )
    assert response.status_code == 409
    assert "já pertence" in error_text(response).lower()
    assert (
        client.get(f"/api/v1/tickets/{ticket['id']}", headers=headers).json()["sprint"]["id"]
        == sprint["id"]
    )


def test_cancelled_ticket_cannot_enter_sprint(client, admin_token, bearer):
    headers = bearer(admin_token)
    client_id = make_client(client, headers)
    sprint = make_sprint(client, headers)
    ticket = create_ticket(client, headers, client_id)
    assert (
        client.post(
            f"/api/v1/tickets/{ticket['id']}/cancel",
            json={"reason": "Cancelado antes de entrar na sprint."},
            headers=headers,
        ).status_code
        == 200
    )

    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/move-to-sprint",
        json={"sprint_id": sprint["id"]},
        headers=headers,
    )
    assert response.status_code == 409
    assert "cancelados" in error_text(response).lower()


def test_return_to_backlog_preserves_data(client, admin_token, bearer):
    headers = bearer(admin_token)
    assignee_id = _me(client, headers)["id"]
    _, sprint, ticket, _ = _setup(client, headers, assignee_id=assignee_id)

    response = client.post(f"/api/v1/tickets/{ticket['id']}/move-to-backlog", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["location"] == "BACKLOG"
    assert body["status"] == "BACKLOG"
    assert body["sprint"] is None
    assert body["board_position"] is None
    assert body["assignee"]["id"] == assignee_id

    backlog = client.get("/api/v1/backlog", params={"limit": 100}, headers=headers).json()
    assert [item["id"] for item in backlog["items"]] == [ticket["id"]]

    # O quadro da Sprint fica vazio.
    assert board_column(get_board(client, headers, sprint["id"]), "TODO") == []

    events = get_events(client, headers, ticket["id"])
    removed = next(item for item in events if item["event_type"] == "TICKET_REMOVED_FROM_SPRINT")
    assert removed["source_sprint"]["id"] == sprint["id"]
    assert removed["new_location"] == "BACKLOG"


def test_transfer_between_sprints_starts_todo(client, admin_token, bearer):
    headers = bearer(admin_token)
    assignee_id = _me(client, headers)["id"]
    _, source, ticket, _ = _setup(client, headers, assignee_id=assignee_id)
    target = make_sprint(client, headers, name="Sprint de destino")

    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/transfer-sprint",
        json={"target_sprint_id": target["id"]},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["sprint"]["id"] == target["id"]
    assert body["status"] == "TODO"
    assert body["location"] == "SPRINT"
    assert body["assignee"]["id"] == assignee_id

    assert board_column(get_board(client, headers, source["id"]), "TODO") == []
    assert [
        item["id"] for item in board_column(get_board(client, headers, target["id"]), "TODO")
    ] == [ticket["id"]]

    events = get_events(client, headers, ticket["id"])
    transferred = next(
        item for item in events if item["event_type"] == "TICKET_TRANSFERRED_BETWEEN_SPRINTS"
    )
    assert transferred["source_sprint"]["id"] == source["id"]
    assert transferred["target_sprint"]["id"] == target["id"]
    assert transferred["new_status"] == "TODO"


def test_cannot_transfer_to_closed_sprint(client, admin_token, bearer):
    headers = bearer(admin_token)
    _, _, ticket, _ = _setup(client, headers)
    closed = make_sprint(client, headers, name="Sprint encerrada")
    assert client.post(f"/api/v1/sprints/{closed['id']}/close", headers=headers).status_code == 200

    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/transfer-sprint",
        json={"target_sprint_id": closed["id"]},
        headers=headers,
    )
    assert response.status_code == 409
    assert "encerrada" in error_text(response).lower()


def test_cannot_transfer_to_same_sprint(client, admin_token, bearer):
    headers = bearer(admin_token)
    _, sprint, ticket, _ = _setup(client, headers)
    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/transfer-sprint",
        json={"target_sprint_id": sprint["id"]},
        headers=headers,
    )
    assert response.status_code == 409
    assert "diferente" in error_text(response).lower()


def test_move_through_all_queues(client, admin_token, bearer):
    headers = bearer(admin_token)
    assignee_id = _me(client, headers)["id"]
    _, sprint, ticket, _ = _setup(client, headers)
    ticket_id = ticket["id"]

    first = move_ticket(
        client,
        headers,
        ticket_id,
        target_status="IN_PROGRESS",
        assignee_id=assignee_id,
    )
    assert first["status"] == "IN_PROGRESS"
    assert first["assignee"]["id"] == assignee_id

    for target in ("BLOCKED", "HOMOLOGATION", "COMPLETED"):
        body = move_ticket(client, headers, ticket_id, target_status=target)
        assert body["status"] == target
        assert body["sprint"]["id"] == sprint["id"]
        assert body["location"] == "SPRINT"

    board = get_board(client, headers, sprint["id"])
    assert board_column(board, "COMPLETED")[0]["id"] == ticket_id

    events = get_events(client, headers, ticket_id)
    types = [item["event_type"] for item in events]
    assert types.count("TICKET_MOVED") == 3
    assert types.count("TICKET_COMPLETED") == 1
    assert "TICKET_ASSIGNEE_CHANGED" in types

    moved = next(item for item in events if item["event_type"] == "TICKET_MOVED")
    assert moved["old_status"] == "TODO"
    assert moved["new_status"] == "IN_PROGRESS"
    assert moved["source_sprint"]["id"] == sprint["id"]
    assert moved["target_sprint"]["id"] == sprint["id"]


def test_move_to_in_progress_requires_assignee(client, admin_token, bearer):
    headers = bearer(admin_token)
    _, _, ticket, _ = _setup(client, headers)

    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/move",
        json={"target_status": "IN_PROGRESS"},
        headers=headers,
    )
    assert response.status_code == 422
    assert "responsável" in error_text(response).lower()
    assert client.get(f"/api/v1/tickets/{ticket['id']}", headers=headers).json()["status"] == "TODO"


def test_assign_and_move_in_same_transaction(client, admin_token, bearer):
    headers = bearer(admin_token)
    assignee_id = _me(client, headers)["id"]
    _, _, ticket, _ = _setup(client, headers)

    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/move",
        json={"target_status": "IN_PROGRESS", "assignee_id": assignee_id},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "IN_PROGRESS"
    assert body["assignee"]["id"] == assignee_id

    events = get_events(client, headers, ticket["id"])
    types = [item["event_type"] for item in events]
    assert "TICKET_ASSIGNEE_CHANGED" in types
    assert types[-1] == "TICKET_MOVED"


def test_reorder_cards_in_same_queue(client, admin_token, bearer):
    headers = bearer(admin_token)
    client_id = make_client(client, headers)
    sprint = make_sprint(client, headers)
    tickets = [create_ticket(client, headers, client_id) for _ in range(3)]
    for ticket in tickets:
        add_to_sprint(client, headers, ticket["id"], sprint["id"])

    board = get_board(client, headers, sprint["id"])
    assert [item["id"] for item in board_column(board, "TODO")] == [
        ticket["id"] for ticket in tickets
    ]

    # t3 para o início (antes de t1).
    move_ticket(
        client,
        headers,
        tickets[2]["id"],
        target_status="TODO",
        after_ticket_id=tickets[0]["id"],
    )
    board = get_board(client, headers, sprint["id"])
    assert [item["id"] for item in board_column(board, "TODO")] == [
        tickets[2]["id"],
        tickets[0]["id"],
        tickets[1]["id"],
    ]

    # t1 para o fim (depois de t2).
    move_ticket(
        client,
        headers,
        tickets[0]["id"],
        target_status="TODO",
        before_ticket_id=tickets[1]["id"],
    )
    board = get_board(client, headers, sprint["id"])
    assert [item["id"] for item in board_column(board, "TODO")] == [
        tickets[2]["id"],
        tickets[1]["id"],
        tickets[0]["id"],
    ]
    positions = [item["board_position"] for item in board_column(board, "TODO")]
    assert positions == sorted(positions)
    assert len(set(positions)) == 3

    events = get_events(client, headers, tickets[2]["id"])
    assert any(item["event_type"] == "TICKET_POSITION_CHANGED" for item in events)


def test_invalid_neighbors_are_rejected(client, admin_token, bearer):
    headers = bearer(admin_token)
    _, _, ticket, _ = _setup(client, headers)
    other_client = make_client(client, headers, cnpj="04252011000110")
    outsider = create_ticket(client, headers, other_client)

    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/move",
        json={"target_status": "TODO", "before_ticket_id": outsider["id"]},
        headers=headers,
    )
    assert response.status_code == 422
    assert "fila de destino" in error_text(response).lower()


def test_cancelled_ticket_cannot_move(client, admin_token, bearer):
    headers = bearer(admin_token)
    _, _, ticket, _ = _setup(client, headers)
    assert (
        client.post(
            f"/api/v1/tickets/{ticket['id']}/cancel",
            json={"reason": "Cancelado durante o fluxo."},
            headers=headers,
        ).status_code
        == 200
    )

    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/move",
        json={"target_status": "BLOCKED"},
        headers=headers,
    )
    assert response.status_code == 409
    assert "cancelados" in error_text(response).lower()


def test_move_in_closed_sprint_is_blocked(client, admin_token, bearer):
    headers = bearer(admin_token)
    _, sprint, ticket, _ = _setup(client, headers)
    assert (
        client.post(
            f"/api/v1/tickets/{ticket['id']}/complete", json={}, headers=headers
        ).status_code
        == 200
    )
    assert client.post(f"/api/v1/sprints/{sprint['id']}/close", headers=headers).status_code == 200

    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/move",
        json={"target_status": "TODO"},
        headers=headers,
    )
    assert response.status_code == 409
    assert "encerrada" in error_text(response).lower()


def test_operator_can_move_cards(client, operator_token, admin_token, bearer):
    admin = bearer(admin_token)
    _, sprint, ticket, _ = _setup(client, admin)
    operator = bearer(operator_token)
    operator_id = _me(client, operator)["id"]

    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/move",
        json={"target_status": "IN_PROGRESS", "assignee_id": operator_id},
        headers=operator,
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "IN_PROGRESS"

    board = get_board(client, operator, sprint["id"])
    assert board_column(board, "IN_PROGRESS")[0]["id"] == ticket["id"]
