"""Testes de criação, validação, edição e cancelamento de atendimentos."""

from datetime import UTC, datetime

from conftest import VALID_CNPJS
from factories import (
    create_ticket,
    error_text,
    get_events,
    make_client,
    make_description,
    ticket_payload,
)

# ---------------------------------------------------------------------------
# Criação
# ---------------------------------------------------------------------------


def test_create_valid_ticket(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    response = client.post("/api/v1/tickets", json=ticket_payload(client_id), headers=headers)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["number"].startswith(f"ATD-{datetime.now(UTC).year}-")
    assert body["requester"] == "João da Silva"
    assert body["label"] == "DUVIDA"
    assert body["location"] == "BACKLOG"
    assert body["status"] == "BACKLOG"
    assert body["assignee"] is None
    assert body["client"]["id"] == client_id
    assert body["created_by"]["email"] == "operator@kanzen.dev"
    assert body["cancellation_reason"] is None
    assert body["completed_at"] is None


def test_create_ticket_without_client(client, operator_token, bearer):
    headers = bearer(operator_token)
    payload = ticket_payload(None)
    payload.pop("client_id")
    response = client.post("/api/v1/tickets", json=payload, headers=headers)
    assert response.status_code == 422


def test_create_ticket_with_unknown_client(client, operator_token, bearer):
    headers = bearer(operator_token)
    payload = ticket_payload("00000000-0000-0000-0000-000000000000")
    response = client.post("/api/v1/tickets", json=payload, headers=headers)
    assert response.status_code == 404


def test_create_ticket_for_inactive_client(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    response = client.patch(
        f"/api/v1/clients/{client_id}/status",
        json={"is_active": False},
        headers=headers,
    )
    assert response.status_code == 200, response.text

    ticket_response = client.post(
        "/api/v1/tickets", json=ticket_payload(client_id), headers=headers
    )
    assert ticket_response.status_code == 422
    assert "inativo" in error_text(ticket_response).lower()


def test_create_ticket_without_requester(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    payload = ticket_payload(client_id)
    payload.pop("requester")
    assert client.post("/api/v1/tickets", json=payload, headers=headers).status_code == 422

    payload["requester"] = "   "
    assert client.post("/api/v1/tickets", json=payload, headers=headers).status_code == 422


def test_create_ticket_without_description(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    payload = ticket_payload(client_id)
    payload.pop("description")
    assert client.post("/api/v1/tickets", json=payload, headers=headers).status_code == 422


def test_create_ticket_with_empty_description(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    payload = ticket_payload(client_id, description={"type": "doc", "content": []})
    response = client.post("/api/v1/tickets", json=payload, headers=headers)
    assert response.status_code == 422
    assert "descrição" in error_text(response).lower()


def test_create_ticket_with_empty_paragraph(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    payload = ticket_payload(
        client_id, description={"type": "doc", "content": [{"type": "paragraph"}]}
    )
    response = client.post("/api/v1/tickets", json=payload, headers=headers)
    assert response.status_code == 422


def test_create_ticket_accepts_full_tiptap_payload(client, operator_token, bearer):
    """Payload realista do editor: títulos, listas ordenadas, links e formatação."""
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    description = {
        "type": "doc",
        "content": [
            {
                "type": "heading",
                "attrs": {"level": 2},
                "content": [{"type": "text", "text": "Falha crítica"}],
            },
            {
                "type": "paragraph",
                "content": [
                    {"type": "text", "text": "Erro ao gerar boleto", "marks": [{"type": "bold"}]},
                    {
                        "type": "text",
                        "text": " com destaque",
                        "marks": [{"type": "highlight", "attrs": {"color": "#fef08a"}}],
                    },
                    {
                        "type": "text",
                        "text": " e link",
                        "marks": [
                            {
                                "type": "link",
                                "attrs": {
                                    "href": "https://kanzen.dev/docs",
                                    "target": "_blank",
                                    "rel": "noopener noreferrer nofollow",
                                    "class": None,
                                    "title": None,
                                },
                            }
                        ],
                    },
                    {"type": "text", "text": " e código", "marks": [{"type": "code"}]},
                ],
            },
            {
                "type": "orderedList",
                "attrs": {"start": 1, "type": None},
                "content": [
                    {
                        "type": "listItem",
                        "content": [
                            {
                                "type": "paragraph",
                                "content": [{"type": "text", "text": "passo um"}],
                            }
                        ],
                    }
                ],
            },
            {
                "type": "bulletList",
                "content": [
                    {
                        "type": "listItem",
                        "content": [
                            {
                                "type": "paragraph",
                                "content": [
                                    {
                                        "type": "text",
                                        "text": "item",
                                        "marks": [{"type": "underline"}],
                                    }
                                ],
                            }
                        ],
                    }
                ],
            },
        ],
    }
    response = client.post(
        "/api/v1/tickets",
        json=ticket_payload(client_id, description=description),
        headers=headers,
    )
    assert response.status_code == 201, response.text
    assert response.json()["description"] == description

    # O texto do documento é pesquisável (coluna gerada).
    found = client.get("/api/v1/tickets", params={"search": "boleto"}, headers=headers).json()
    assert found["total"] == 1


def test_create_ticket_rejects_unknown_node_type(client, operator_token, bearer):
    """Bloco fora da lista branca (ex.: HTML arbitrário) é rejeitado."""
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    payload = ticket_payload(
        client_id,
        description={
            "type": "doc",
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "<script>alert(1)</script>"}],
                    "attrs": {"onclick": "alert(1)"},
                }
            ],
        },
    )
    response = client.post("/api/v1/tickets", json=payload, headers=headers)
    assert response.status_code == 422


def test_create_ticket_rejects_dangerous_link(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    payload = ticket_payload(
        client_id,
        description={
            "type": "doc",
            "content": [
                {
                    "type": "paragraph",
                    "content": [
                        {
                            "type": "text",
                            "text": "clique aqui",
                            "marks": [{"type": "link", "attrs": {"href": "javascript:alert(1)"}}],
                        }
                    ],
                }
            ],
        },
    )
    response = client.post("/api/v1/tickets", json=payload, headers=headers)
    assert response.status_code == 422


def test_create_ticket_without_label(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    payload = ticket_payload(client_id)
    payload.pop("label")
    assert client.post("/api/v1/tickets", json=payload, headers=headers).status_code == 422


def test_create_ticket_with_invalid_label(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    payload = ticket_payload(client_id, label="PERSONALIZADA")
    assert client.post("/api/v1/tickets", json=payload, headers=headers).status_code == 422


def test_assignee_is_optional(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    body = create_ticket(client, headers, client_id, assignee_id=None)
    assert body["assignee"] is None


def test_create_ticket_with_assignee(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    operator = client.get("/api/v1/auth/me", headers=headers).json()
    body = create_ticket(client, headers, client_id, assignee_id=operator["id"])
    assert body["assignee"]["id"] == operator["id"]


def test_create_ticket_with_inactive_assignee(client, admin_token, bearer):
    headers = bearer(admin_token)
    client_id = make_client(client, headers)
    created = client.post(
        "/api/v1/users",
        json={
            "name": "Operador Inativo",
            "email": "inativo@kanzen.dev",
            "password": "1234",
            "role": "OPERATOR",
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    user_id = created.json()["id"]
    client.patch(f"/api/v1/users/{user_id}/status", json={"is_active": False}, headers=headers)

    response = client.post(
        "/api/v1/tickets", json=ticket_payload(client_id, assignee_id=user_id), headers=headers
    )
    assert response.status_code == 422
    assert "ativo" in error_text(response).lower()


def test_create_ticket_requires_authentication(client):
    response = client.post("/api/v1/tickets", json={})
    assert response.status_code == 401


def test_create_ticket_ignores_informed_number(client, operator_token, bearer):
    """O número é gerado exclusivamente pelo backend."""
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    payload = ticket_payload(
        client_id, number="ATD-1999-999999", location="SPRINT", status="COMPLETED"
    )
    response = client.post("/api/v1/tickets", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["number"] != "ATD-1999-999999"
    assert body["number"].startswith(f"ATD-{datetime.now(UTC).year}-")
    assert body["location"] == "BACKLOG"
    assert body["status"] == "BACKLOG"


# ---------------------------------------------------------------------------
# Consulta
# ---------------------------------------------------------------------------


def test_get_ticket_by_id(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    created = create_ticket(client, headers, client_id)
    response = client.get(f"/api/v1/tickets/{created['id']}", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["number"] == created["number"]
    assert body["created_by"]["email"] == "operator@kanzen.dev"


def test_get_unknown_ticket_returns_404(client, operator_token, bearer):
    headers = bearer(operator_token)
    response = client.get("/api/v1/tickets/00000000-0000-0000-0000-000000000000", headers=headers)
    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Edição
# ---------------------------------------------------------------------------


def _update(client, headers, ticket_id, **overrides):
    current = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers).json()
    payload = {
        "client_id": current["client"]["id"],
        "requester": current["requester"],
        "description": current["description"],
        "label": current["label"],
        "assignee_id": current["assignee"]["id"] if current["assignee"] else None,
    }
    payload.update(overrides)
    return client.put(f"/api/v1/tickets/{ticket_id}", json=payload, headers=headers)


def test_edit_requester(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    created = create_ticket(client, headers, client_id)
    response = _update(client, headers, created["id"], requester="Maria Souza")
    assert response.status_code == 200, response.text
    assert response.json()["requester"] == "Maria Souza"


def test_edit_label_generates_event(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    created = create_ticket(client, headers, client_id)
    response = _update(client, headers, created["id"], label="CORRECAO_URGENTE")
    assert response.status_code == 200, response.text
    assert response.json()["label"] == "CORRECAO_URGENTE"

    events = get_events(client, headers, created["id"])
    label_events = [e for e in events if e["event_type"] == "TICKET_LABEL_CHANGED"]
    assert len(label_events) == 1
    assert label_events[0]["old_values"]["label"] == "DUVIDA"
    assert label_events[0]["new_values"]["label"] == "CORRECAO_URGENTE"


def test_edit_assignee_generates_event(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    created = create_ticket(client, headers, client_id)
    operator = client.get("/api/v1/auth/me", headers=headers).json()

    response = _update(client, headers, created["id"], assignee_id=operator["id"])
    assert response.status_code == 200, response.text
    assert response.json()["assignee"]["id"] == operator["id"]

    events = get_events(client, headers, created["id"])
    assignee_events = [e for e in events if e["event_type"] == "TICKET_ASSIGNEE_CHANGED"]
    assert len(assignee_events) == 1
    assert assignee_events[0]["old_values"]["assignee"] is None
    assert assignee_events[0]["new_values"]["assignee"]["name"] == operator["name"]

    # Remoção do responsável também é registrada.
    response = _update(client, headers, created["id"], assignee_id=None)
    assert response.status_code == 200
    assert response.json()["assignee"] is None
    events = get_events(client, headers, created["id"])
    assert len([e for e in events if e["event_type"] == "TICKET_ASSIGNEE_CHANGED"]) == 2


def test_edit_client_generates_event_with_old_and_new(client, operator_token, bearer):
    headers = bearer(operator_token)
    first = make_client(client, headers)
    second = make_client(client, headers, legal_name="Segunda Empresa Ltda", cnpj=VALID_CNPJS[1])
    created = create_ticket(client, headers, first)

    response = _update(client, headers, created["id"], client_id=second)
    assert response.status_code == 200, response.text
    assert response.json()["client"]["id"] == second

    events = get_events(client, headers, created["id"])
    updated = [e for e in events if e["event_type"] == "TICKET_UPDATED"]
    assert len(updated) == 1
    assert updated[0]["old_values"]["client_id"] == first
    assert updated[0]["old_values"]["client_name"] == "Empresa Exemplo Ltda"
    assert updated[0]["new_values"]["client_id"] == second
    assert updated[0]["new_values"]["client_name"] == "Segunda Empresa Ltda"


def test_edit_description_generates_event(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    created = create_ticket(client, headers, client_id)

    response = _update(
        client,
        headers,
        created["id"],
        description=make_description("Nova descrição com mais detalhes."),
    )
    assert response.status_code == 200, response.text

    events = get_events(client, headers, created["id"])
    updated = [e for e in events if e["event_type"] == "TICKET_UPDATED"]
    assert len(updated) == 1
    assert "description" in updated[0]["old_values"]
    assert "description" in updated[0]["new_values"]


def test_edit_without_changes_generates_no_event(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    created = create_ticket(client, headers, client_id)
    before = client.get(f"/api/v1/tickets/{created['id']}", headers=headers).json()

    response = _update(client, headers, created["id"])
    assert response.status_code == 200, response.text

    after = client.get(f"/api/v1/tickets/{created['id']}", headers=headers).json()
    assert after["updated_at"] == before["updated_at"]
    assert after == before

    events = get_events(client, headers, created["id"])
    assert [e["event_type"] for e in events] == ["TICKET_CREATED"]


def test_edit_cannot_change_number_location_or_status(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    created = create_ticket(client, headers, client_id)

    current = client.get(f"/api/v1/tickets/{created['id']}", headers=headers).json()
    payload = {
        "client_id": current["client"]["id"],
        "requester": "Outro Solicitante",
        "description": current["description"],
        "label": current["label"],
        "assignee_id": None,
        "number": "ATD-1999-000001",
        "location": "SPRINT",
        "status": "COMPLETED",
        "created_at": "2000-01-01T00:00:00Z",
    }
    response = client.put(f"/api/v1/tickets/{created['id']}", json=payload, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["number"] == created["number"]
    assert body["location"] == "BACKLOG"
    assert body["status"] == "BACKLOG"
    assert body["created_at"] == created["created_at"]


def test_edit_unknown_ticket_returns_404(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    payload = ticket_payload(client_id)
    response = client.put(
        "/api/v1/tickets/00000000-0000-0000-0000-000000000000",
        json=payload,
        headers=headers,
    )
    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Cancelamento
# ---------------------------------------------------------------------------


def test_cancel_ticket(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    created = create_ticket(client, headers, client_id)

    response = client.post(
        f"/api/v1/tickets/{created['id']}/cancel",
        json={"reason": "Solicitação duplicada pelo cliente."},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "CANCELLED"
    assert body["location"] == "BACKLOG"  # localização anterior preservada
    assert body["cancellation_reason"] == "Solicitação duplicada pelo cliente."
    assert body["cancelled_at"] is not None
    assert body["cancelled_by"]["email"] == "operator@kanzen.dev"
    # Dados permanecem preservados.
    assert body["requester"] == created["requester"]
    assert body["description"] == created["description"]
    assert body["label"] == created["label"]


def test_cancel_ticket_requires_reason(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    created = create_ticket(client, headers, client_id)

    response = client.post(f"/api/v1/tickets/{created['id']}/cancel", json={}, headers=headers)
    assert response.status_code == 422

    response = client.post(
        f"/api/v1/tickets/{created['id']}/cancel", json={"reason": "   "}, headers=headers
    )
    assert response.status_code == 422


def test_cancel_ticket_twice_returns_409(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    created = create_ticket(client, headers, client_id)

    first = client.post(
        f"/api/v1/tickets/{created['id']}/cancel",
        json={"reason": "Motivo válido para cancelar."},
        headers=headers,
    )
    assert first.status_code == 200
    second = client.post(
        f"/api/v1/tickets/{created['id']}/cancel",
        json={"reason": "Tentativa de cancelar novamente."},
        headers=headers,
    )
    assert second.status_code == 409

    events = get_events(client, headers, created["id"])
    assert len([e for e in events if e["event_type"] == "TICKET_CANCELLED"]) == 1


def test_cancel_ticket_registers_event(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    created = create_ticket(client, headers, client_id)
    client.post(
        f"/api/v1/tickets/{created['id']}/cancel",
        json={"reason": "Fora do escopo da Kanzen."},
        headers=headers,
    )

    events = get_events(client, headers, created["id"])
    cancelled = [e for e in events if e["event_type"] == "TICKET_CANCELLED"]
    assert len(cancelled) == 1
    assert cancelled[0]["old_values"]["status"] == "BACKLOG"
    assert cancelled[0]["new_values"]["status"] == "CANCELLED"
    assert cancelled[0]["metadata"]["reason"] == "Fora do escopo da Kanzen."
    assert cancelled[0]["metadata"]["previous_location"] == "BACKLOG"
    assert cancelled[0]["user"]["email"] == "operator@kanzen.dev"


def test_cancelled_ticket_remains_queryable(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    created = create_ticket(client, headers, client_id)
    client.post(
        f"/api/v1/tickets/{created['id']}/cancel",
        json={"reason": "Cancelado para teste."},
        headers=headers,
    )

    response = client.get(f"/api/v1/tickets/{created['id']}", headers=headers)
    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"


def test_ticket_has_no_physical_delete(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers)
    created = create_ticket(client, headers, client_id)
    response = client.delete(f"/api/v1/tickets/{created['id']}", headers=headers)
    assert response.status_code == 405
    assert client.get(f"/api/v1/tickets/{created['id']}", headers=headers).status_code == 200
