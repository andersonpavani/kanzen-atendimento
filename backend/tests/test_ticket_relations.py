"""Testes dos relacionamentos entre atendimentos (bidirecionais)."""

from conftest import VALID_CNPJS
from factories import create_ticket, get_events, make_client


def _two_tickets(client, headers, *, other_client: bool = False):
    first_client = make_client(client, headers)
    second_client = (
        make_client(
            client,
            headers,
            legal_name="Outra Empresa Ltda",
            trade_name="Outra",
            cnpj=VALID_CNPJS[1],
        )
        if other_client
        else first_client
    )
    first = create_ticket(client, headers, first_client)
    second = create_ticket(client, headers, second_client)
    return first, second


def test_create_relation(client, operator_token, bearer):
    headers = bearer(operator_token)
    first, second = _two_tickets(client, headers)

    response = client.post(
        f"/api/v1/tickets/{first['id']}/relations",
        json={"target_ticket_id": second["id"]},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["ticket"]["id"] == second["id"]
    assert body["relation_id"]
    assert body["relation_created_by"]["email"] == "operator@kanzen.dev"


def test_relation_is_visible_from_both_sides(client, operator_token, bearer):
    headers = bearer(operator_token)
    first, second = _two_tickets(client, headers)
    client.post(
        f"/api/v1/tickets/{first['id']}/relations",
        json={"target_ticket_id": second["id"]},
        headers=headers,
    )

    from_first = client.get(f"/api/v1/tickets/{first['id']}/relations", headers=headers)
    from_second = client.get(f"/api/v1/tickets/{second['id']}/relations", headers=headers)
    assert from_first.status_code == 200
    assert from_second.status_code == 200
    assert [r["ticket"]["id"] for r in from_first.json()] == [second["id"]]
    assert [r["ticket"]["id"] for r in from_second.json()] == [first["id"]]
    # O mesmo relacionamento (mesmo id) visto dos dois lados.
    assert from_first.json()[0]["relation_id"] == from_second.json()[0]["relation_id"]


def test_relation_across_different_clients(client, operator_token, bearer):
    headers = bearer(operator_token)
    first, second = _two_tickets(client, headers, other_client=True)
    response = client.post(
        f"/api/v1/tickets/{first['id']}/relations",
        json={"target_ticket_id": second["id"]},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    listed = client.get(f"/api/v1/tickets/{first['id']}/relations", headers=headers).json()
    assert listed[0]["ticket"]["client"]["id"] == second["client"]["id"]
    assert listed[0]["ticket"]["client"]["id"] != first["client"]["id"]


def test_self_relation_is_rejected(client, operator_token, bearer):
    headers = bearer(operator_token)
    first, _ = _two_tickets(client, headers)
    response = client.post(
        f"/api/v1/tickets/{first['id']}/relations",
        json={"target_ticket_id": first["id"]},
        headers=headers,
    )
    assert response.status_code == 422
    assert "ele mesmo" in response.json()["detail"]


def test_duplicate_relation_is_rejected_in_either_direction(client, operator_token, bearer):
    headers = bearer(operator_token)
    first, second = _two_tickets(client, headers)

    direct = client.post(
        f"/api/v1/tickets/{first['id']}/relations",
        json={"target_ticket_id": second["id"]},
        headers=headers,
    )
    assert direct.status_code == 201

    reverse = client.post(
        f"/api/v1/tickets/{second['id']}/relations",
        json={"target_ticket_id": first["id"]},
        headers=headers,
    )
    assert reverse.status_code == 409

    assert len(client.get(f"/api/v1/tickets/{first['id']}/relations", headers=headers).json()) == 1


def test_relation_to_unknown_ticket(client, operator_token, bearer):
    headers = bearer(operator_token)
    first, _ = _two_tickets(client, headers)
    response = client.post(
        f"/api/v1/tickets/{first['id']}/relations",
        json={"target_ticket_id": "00000000-0000-0000-0000-000000000000"},
        headers=headers,
    )
    assert response.status_code == 404


def test_relation_registers_events_on_both_tickets(client, operator_token, bearer):
    headers = bearer(operator_token)
    first, second = _two_tickets(client, headers)
    client.post(
        f"/api/v1/tickets/{first['id']}/relations",
        json={"target_ticket_id": second["id"]},
        headers=headers,
    )

    first_events = get_events(client, headers, first["id"])
    second_events = get_events(client, headers, second["id"])

    created_first = [e for e in first_events if e["event_type"] == "TICKET_RELATION_CREATED"]
    created_second = [e for e in second_events if e["event_type"] == "TICKET_RELATION_CREATED"]
    assert len(created_first) == 1
    assert len(created_second) == 1
    assert created_first[0]["metadata"]["related_ticket_id"] == second["id"]
    assert created_first[0]["metadata"]["related_ticket_number"] == second["number"]
    assert created_second[0]["metadata"]["related_ticket_id"] == first["id"]


def test_remove_relation(client, operator_token, bearer):
    headers = bearer(operator_token)
    first, second = _two_tickets(client, headers)
    created = client.post(
        f"/api/v1/tickets/{first['id']}/relations",
        json={"target_ticket_id": second["id"]},
        headers=headers,
    ).json()

    response = client.delete(
        f"/api/v1/tickets/{first['id']}/relations/{created['relation_id']}",
        headers=headers,
    )
    assert response.status_code == 204

    assert client.get(f"/api/v1/tickets/{first['id']}/relations", headers=headers).json() == []
    assert client.get(f"/api/v1/tickets/{second['id']}/relations", headers=headers).json() == []

    # Atendimentos permanecem intactos.
    assert client.get(f"/api/v1/tickets/{first['id']}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/tickets/{second['id']}", headers=headers).status_code == 200

    first_events = get_events(client, headers, first["id"])
    removed = [e for e in first_events if e["event_type"] == "TICKET_RELATION_REMOVED"]
    assert len(removed) == 1
    assert removed[0]["metadata"]["related_ticket_id"] == second["id"]


def test_remove_relation_from_the_other_side(client, operator_token, bearer):
    """A remoção pode partir de qualquer um dos dois atendimentos."""
    headers = bearer(operator_token)
    first, second = _two_tickets(client, headers)
    created = client.post(
        f"/api/v1/tickets/{first['id']}/relations",
        json={"target_ticket_id": second["id"]},
        headers=headers,
    ).json()

    response = client.delete(
        f"/api/v1/tickets/{second['id']}/relations/{created['relation_id']}",
        headers=headers,
    )
    assert response.status_code == 204
    assert client.get(f"/api/v1/tickets/{first['id']}/relations", headers=headers).json() == []


def test_remove_unknown_relation(client, operator_token, bearer):
    headers = bearer(operator_token)
    first, _ = _two_tickets(client, headers)
    response = client.delete(
        f"/api/v1/tickets/{first['id']}/relations/00000000-0000-0000-0000-000000000000",
        headers=headers,
    )
    assert response.status_code == 404


def test_relation_of_unknown_ticket(client, operator_token, bearer):
    headers = bearer(operator_token)
    response = client.get(
        "/api/v1/tickets/00000000-0000-0000-0000-000000000000/relations",
        headers=headers,
    )
    assert response.status_code == 404
