"""Testes de notificações persistentes (Fase 4)."""

import itertools

from conftest import VALID_CNPJS
from factories import add_to_sprint, create_ticket, make_client, make_sprint

_CLIENT_COUNTER = itertools.count()


def _ticket(client, headers, **overrides):
    cnpj = VALID_CNPJS[next(_CLIENT_COUNTER) % len(VALID_CNPJS)]
    client_id = make_client(client, headers, cnpj=cnpj)
    return create_ticket(client, headers, client_id, **overrides)


def _assign(client, headers, ticket, assignee_id):
    payload = {
        "client_id": ticket["client"]["id"],
        "requester": ticket["requester"],
        "description": ticket["description"],
        "label": ticket["label"],
        "assignee_id": assignee_id,
    }
    return client.put(f"/api/v1/tickets/{ticket['id']}", json=payload, headers=headers)


def _notifications(client, headers, **params):
    response = client.get("/api/v1/notifications", params=params, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _unread(client, headers):
    response = client.get("/api/v1/notifications/unread-count", headers=headers)
    assert response.status_code == 200
    return response.json()["count"]


def test_assignment_notifies_new_assignee(
    client, operator_token, other_operator_token, other_operator_user, bearer
):
    actor = bearer(operator_token)
    recipient = bearer(other_operator_token)
    ticket = _ticket(client, actor)

    assert _assign(client, actor, ticket, str(other_operator_user.id)).status_code == 200

    page = _notifications(client, recipient)
    assert page["total"] == 1
    item = page["items"][0]
    assert item["type"] == "TICKET_ASSIGNED"
    assert item["ticket_id"] == ticket["id"]
    assert item["message"] == f"Você foi atribuído ao atendimento {ticket['number']}."
    assert item["read_at"] is None
    assert item["is_read"] is False

    # O ator não recebe notificação pelo próprio ato.
    assert _notifications(client, actor)["total"] == 0


def test_assignment_on_creation_notifies_assignee(
    client, operator_token, other_operator_token, other_operator_user, bearer
):
    actor = bearer(operator_token)
    recipient = bearer(other_operator_token)
    ticket = _ticket(client, actor, assignee_id=str(other_operator_user.id))
    items = _notifications(client, recipient)["items"]
    assert len(items) == 1
    assert items[0]["type"] == "TICKET_ASSIGNED"
    assert items[0]["ticket_id"] == ticket["id"]


def test_no_notification_when_assignee_does_not_change_or_is_removed(
    client, operator_token, other_operator_token, other_operator_user, bearer
):
    actor = bearer(operator_token)
    recipient = bearer(other_operator_token)
    ticket = _ticket(client, actor)
    _assign(client, actor, ticket, str(other_operator_user.id))
    assert _notifications(client, recipient)["total"] == 1

    # Mesmo responsável: sem nova notificação.
    _assign(client, actor, ticket, str(other_operator_user.id))
    assert _notifications(client, recipient)["total"] == 1

    # Remoção de responsável: sem notificação.
    _assign(client, actor, ticket, None)
    assert _notifications(client, recipient)["total"] == 1


def test_self_assignment_does_not_notify_actor(client, operator_token, operator_user, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    assert _assign(client, headers, ticket, str(operator_user.id)).status_code == 200
    assert _notifications(client, headers)["total"] == 0


def test_new_comment_notifies_current_assignee(
    client,
    operator_token,
    other_operator_token,
    other_operator_user,
    bearer,
):
    actor = bearer(operator_token)
    assignee = bearer(other_operator_token)
    ticket = _ticket(client, actor, assignee_id=str(other_operator_user.id))
    # A atribuição na criação já gerou uma notificação.
    assert _notifications(client, assignee)["total"] == 1

    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/comments",
        json={"content": "Conteúdo sigiloso do comentário"},
        headers=actor,
    )
    assert response.status_code == 201

    items = _notifications(client, assignee)["items"]
    assert len(items) == 2
    comment_notification = next(i for i in items if i["type"] == "TICKET_NEW_COMMENT")
    assert comment_notification["message"] == (
        f"Novo comentário no atendimento {ticket['number']}."
    )
    assert "Conteúdo sigiloso" not in comment_notification["message"]
    assert "Conteúdo sigiloso" not in str(comment_notification["metadata"])


def test_assignee_commenting_does_not_notify_self(client, operator_token, operator_user, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers, assignee_id=str(operator_user.id))
    assert _notifications(client, headers)["total"] == 0

    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/comments",
        json={"content": "Comentário do próprio responsável"},
        headers=headers,
    )
    assert response.status_code == 201
    assert _notifications(client, headers)["total"] == 0


def test_comment_without_assignee_does_not_notify(
    client, operator_token, other_operator_token, bearer
):
    actor = bearer(operator_token)
    ticket = _ticket(client, actor)
    response = client.post(
        f"/api/v1/tickets/{ticket['id']}/comments",
        json={"content": "Sem responsável"},
        headers=actor,
    )
    assert response.status_code == 201
    assert _notifications(client, actor)["total"] == 0
    assert _notifications(client, bearer(other_operator_token))["total"] == 0


def test_other_events_do_not_generate_notifications(
    client, operator_token, admin_token, other_operator_token, bearer
):
    actor = bearer(operator_token)
    assignee = bearer(other_operator_token)
    sprint = make_sprint(client, bearer(admin_token))
    ticket = _ticket(client, actor)

    # Alteração de etiqueta.
    payload = {
        "client_id": ticket["client"]["id"],
        "requester": ticket["requester"],
        "description": ticket["description"],
        "label": "EVOLUCAO",
        "assignee_id": None,
    }
    assert (
        client.put(f"/api/v1/tickets/{ticket['id']}", json=payload, headers=actor).status_code
        == 200
    )
    # Sprint e movimentações.
    add_to_sprint(client, actor, ticket["id"], sprint["id"])
    assert (
        client.post(
            f"/api/v1/tickets/{ticket['id']}/move",
            json={"target_status": "BLOCKED"},
            headers=actor,
        ).status_code
        == 200
    )
    assert (
        client.post(f"/api/v1/tickets/{ticket['id']}/complete", json={}, headers=actor).status_code
        == 200
    )
    # Cancelamento de outro atendimento.
    other = _ticket(client, actor)
    assert (
        client.post(
            f"/api/v1/tickets/{other['id']}/cancel",
            json={"reason": "Cancelado em teste."},
            headers=actor,
        ).status_code
        == 200
    )

    assert _notifications(client, actor)["total"] == 0
    assert _notifications(client, assignee)["total"] == 0


def test_notifications_are_private_and_can_be_marked_read(
    client, operator_token, other_operator_token, other_operator_user, bearer
):
    actor = bearer(operator_token)
    recipient = bearer(other_operator_token)
    ticket = _ticket(client, actor)
    _assign(client, actor, ticket, str(other_operator_user.id))
    notification_id = _notifications(client, recipient)["items"][0]["id"]

    # Terceiros não visualizam nem marcam como lidas.
    assert _notifications(client, actor)["total"] == 0
    assert (
        client.post(f"/api/v1/notifications/{notification_id}/read", headers=actor).status_code
        == 404
    )

    assert _unread(client, recipient) == 1
    response = client.post(f"/api/v1/notifications/{notification_id}/read", headers=recipient)
    assert response.status_code == 200
    assert response.json()["is_read"] is True
    assert _unread(client, recipient) == 0

    # Filtro por lidas/não lidas.
    assert _notifications(client, recipient, is_read=True)["total"] == 1
    assert _notifications(client, recipient, is_read=False)["total"] == 0


def test_mark_all_as_read(
    client, operator_token, other_operator_token, other_operator_user, bearer
):
    actor = bearer(operator_token)
    recipient = bearer(other_operator_token)
    for _ in range(3):
        ticket = _ticket(client, actor)
        _assign(client, actor, ticket, str(other_operator_user.id))

    assert _unread(client, recipient) == 3
    response = client.post("/api/v1/notifications/read-all", headers=recipient)
    assert response.status_code == 200
    assert response.json()["updated"] == 3
    assert _unread(client, recipient) == 0
    assert _notifications(client, recipient, is_read=False)["total"] == 0


def test_notifications_require_authentication(client):
    assert client.get("/api/v1/notifications").status_code == 401
    assert client.get("/api/v1/notifications/unread-count").status_code == 401
    assert client.post("/api/v1/notifications/read-all").status_code == 401
