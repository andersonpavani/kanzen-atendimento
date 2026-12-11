"""Testes da pesquisa rápida/global da Fase 6 (palette e filtros novos)."""

from conftest import VALID_CNPJS
from factories import add_to_sprint, create_ticket, make_client, make_description, make_sprint


def _quick(client, headers, term="", **params):
    response = client.get(
        "/api/v1/tickets/quick-search",
        params={"q": term, **params},
        headers=headers,
    )
    return response


def _setup(client, headers):
    client_id = make_client(
        client,
        headers,
        legal_name="Comércio Ação Ltda",
        trade_name="Ação",
        cnpj=VALID_CNPJS[0],
    )
    first = create_ticket(
        client,
        headers,
        client_id,
        requester="João da Silva",
        description=make_description("Falha na emissão de DANFE do cliente."),
        label="DUVIDA",
    )
    second = create_ticket(
        client,
        headers,
        client_id,
        requester="Maria Souza",
        description=make_description("Solicitação de evolução no relatório financeiro."),
        label="EVOLUCAO",
    )
    return client_id, first, second


def test_quick_search_requires_authentication(client):
    response = client.get("/api/v1/tickets/quick-search", params={"q": "ATD"})
    assert response.status_code == 401


def test_quick_search_requires_at_least_two_characters(client, operator_token, bearer):
    headers = bearer(operator_token)
    assert _quick(client, headers, "A").status_code == 422


def test_quick_search_finds_by_number_and_returns_lightweight_item(client, operator_token, bearer):
    headers = bearer(operator_token)
    _, first, _ = _setup(client, headers)

    response = _quick(client, headers, first["number"][-6:])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["id"] == first["id"]
    assert item["number"] == first["number"]
    assert item["client"]["legal_name"] == "Comércio Ação Ltda"
    assert item["status"] == "BACKLOG"
    assert item["location"] == "BACKLOG"
    assert item["description_snippet"]
    # A pesquisa rápida não devolve o JSONB completo da descrição.
    assert "description" not in item
    assert "attachments" not in item


def test_quick_search_is_accent_insensitive_for_client_and_requester(
    client, operator_token, bearer
):
    headers = bearer(operator_token)
    _, first, second = _setup(client, headers)

    by_client = _quick(client, headers, "comercio acao").json()
    assert {item["id"] for item in by_client["items"]} == {first["id"], second["id"]}

    by_requester = _quick(client, headers, "joao").json()
    assert [item["id"] for item in by_requester["items"]] == [first["id"]]

    by_description = _quick(client, headers, "relatorio financeiro").json()
    assert [item["id"] for item in by_description["items"]] == [second["id"]]


def test_quick_search_snippet_contains_match(client, operator_token, bearer):
    headers = bearer(operator_token)
    _, first, _ = _setup(client, headers)

    item = _quick(client, headers, "DANFE").json()["items"][0]
    assert "DANFE" in item["description_snippet"]
    assert item["id"] == first["id"]


def test_quick_search_respects_limit_and_exposes_total(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id = make_client(client, headers, cnpj=VALID_CNPJS[1])
    for index in range(12):
        create_ticket(
            client,
            headers,
            client_id,
            requester=f"Solicitante {index}",
            description=make_description(f"Chamado repetido numero {index}."),
        )

    body = _quick(client, headers, "Chamado repetido", limit=5).json()
    assert body["total"] == 12
    assert len(body["items"]) == 5

    assert _quick(client, headers, "Chamado", limit=11).status_code == 422


def test_quick_search_includes_cancelled_ticket(client, operator_token, bearer):
    headers = bearer(operator_token)
    _, first, _ = _setup(client, headers)
    response = client.post(
        f"/api/v1/tickets/{first['id']}/cancel",
        json={"reason": "Solicitação duplicada."},
        headers=headers,
    )
    assert response.status_code == 200, response.text

    item = _quick(client, headers, first["number"]).json()["items"][0]
    assert item["status"] == "CANCELLED"
    assert item["cancelled_at"] is not None


def test_advanced_filters_combine_number_requester_and_client(client, operator_token, bearer):
    headers = bearer(operator_token)
    client_id, first, second = _setup(client, headers)

    body = client.get(
        "/api/v1/tickets",
        params={"number": first["number"][-4:], "client_id": client_id, "requester": "João"},
        headers=headers,
    ).json()
    assert [item["id"] for item in body["items"]] == [first["id"]]

    body = client.get(
        "/api/v1/tickets",
        params={"client_id": client_id, "requester": "maria"},
        headers=headers,
    ).json()
    assert [item["id"] for item in body["items"]] == [second["id"]]


def test_advanced_filter_by_sprint(client, admin_token, bearer):
    headers = bearer(admin_token)
    client_id = make_client(client, headers)
    first = create_ticket(client, headers, client_id, description=make_description("Primeiro."))
    second = create_ticket(client, headers, client_id, description=make_description("Segundo."))
    sprint = make_sprint(client, headers)
    add_to_sprint(client, headers, first["id"], sprint["id"])

    body = client.get("/api/v1/tickets", params={"sprint_id": sprint["id"]}, headers=headers).json()
    assert [item["id"] for item in body["items"]] == [first["id"]]
    assert second["id"] not in [item["id"] for item in body["items"]]


def test_search_escapes_like_wildcards(client, operator_token, bearer):
    headers = bearer(operator_token)
    _setup(client, headers)

    body = client.get("/api/v1/tickets", params={"search": "%"}, headers=headers).json()
    assert body["total"] == 0
