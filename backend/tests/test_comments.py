"""Testes de comentários (Fase 4)."""

import itertools

from conftest import VALID_CNPJS
from factories import create_ticket, get_events, make_client

_CLIENT_COUNTER = itertools.count()


def _ticket(client, headers, **overrides):
    cnpj = VALID_CNPJS[next(_CLIENT_COUNTER) % len(VALID_CNPJS)]
    client_id = make_client(client, headers, cnpj=cnpj)
    return create_ticket(client, headers, client_id, **overrides)


def _post(client, headers, ticket_id, content):
    return client.post(
        f"/api/v1/tickets/{ticket_id}/comments",
        json={"content": content},
        headers=headers,
    )


def test_create_and_list_comment(client, operator_token, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)

    response = _post(client, headers, ticket["id"], "  Primeiro comentário  ")
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["content"] == "Primeiro comentário"
    assert body["ticket_id"] == ticket["id"]
    assert body["user"]["email"] == "operator@kanzen.dev"
    assert body["is_edited"] is False
    assert body["deleted_at"] is None

    listing = client.get(f"/api/v1/tickets/{ticket['id']}/comments", headers=headers)
    assert listing.status_code == 200
    page = listing.json()
    assert page["total"] == 1
    assert page["items"][0]["id"] == body["id"]


def test_empty_comment_is_rejected(client, operator_token, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    response = _post(client, headers, ticket["id"], "   \n\t ")
    assert response.status_code == 422
    assert "vazio" in response.text.lower()


def test_comment_requires_authentication(client, operator_token, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    response = client.post(f"/api/v1/tickets/{ticket['id']}/comments", json={"content": "olá"})
    assert response.status_code == 401


def test_author_can_edit_own_comment(client, operator_token, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    comment = _post(client, headers, ticket["id"], "Texto original").json()

    response = client.put(
        f"/api/v1/comments/{comment['id']}",
        json={"content": "Texto editado"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    edited = response.json()
    assert edited["content"] == "Texto editado"
    assert edited["is_edited"] is True

    events = get_events(client, headers, ticket["id"])
    updated = [e for e in events if e["event_type"] == "TICKET_COMMENT_UPDATED"]
    assert len(updated) == 1
    assert updated[0]["old_values"]["content"] == "Texto original"
    assert updated[0]["new_values"]["content"] == "Texto editado"


def test_other_user_cannot_edit_or_delete_comment(
    client, operator_token, other_operator_token, bearer
):
    owner = bearer(operator_token)
    other = bearer(other_operator_token)
    ticket = _ticket(client, owner)
    comment = _post(client, owner, ticket["id"], "Comentário do autor").json()

    edit = client.put(
        f"/api/v1/comments/{comment['id']}",
        json={"content": "invasão"},
        headers=other,
    )
    assert edit.status_code == 403

    delete = client.delete(f"/api/v1/comments/{comment['id']}", headers=other)
    assert delete.status_code == 403

    # Nada mudou.
    listing = client.get(f"/api/v1/tickets/{ticket['id']}/comments", headers=owner).json()
    assert listing["items"][0]["content"] == "Comentário do autor"


def test_author_can_delete_comment_logically(client, operator_token, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    comment = _post(client, headers, ticket["id"], "Será excluído").json()

    response = client.delete(f"/api/v1/comments/{comment['id']}", headers=headers)
    assert response.status_code == 204

    listing = client.get(f"/api/v1/tickets/{ticket['id']}/comments", headers=headers).json()
    assert listing["total"] == 0

    # Exclusão repetida e edição de comentário excluído são bloqueadas.
    assert client.delete(f"/api/v1/comments/{comment['id']}", headers=headers).status_code == 409
    edit = client.put(
        f"/api/v1/comments/{comment['id']}",
        json={"content": "não pode"},
        headers=headers,
    )
    assert edit.status_code == 409

    events = get_events(client, headers, ticket["id"])
    deleted = [e for e in events if e["event_type"] == "TICKET_COMMENT_DELETED"]
    assert len(deleted) == 1
    assert deleted[0]["old_values"]["comment_id"] == comment["id"]


def test_comment_creation_is_audited(client, operator_token, bearer):
    headers = bearer(operator_token)
    ticket = _ticket(client, headers)
    comment = _post(client, headers, ticket["id"], "Conteúdo auditado").json()

    events = get_events(client, headers, ticket["id"])
    created = [e for e in events if e["event_type"] == "TICKET_COMMENT_CREATED"]
    assert len(created) == 1
    assert created[0]["new_values"]["comment_id"] == comment["id"]
    assert created[0]["new_values"]["content"] == "Conteúdo auditado"


def test_comments_of_unknown_ticket(client, operator_token, bearer):
    headers = bearer(operator_token)
    response = client.get(
        "/api/v1/tickets/00000000-0000-0000-0000-000000000000/comments",
        headers=headers,
    )
    assert response.status_code == 404
