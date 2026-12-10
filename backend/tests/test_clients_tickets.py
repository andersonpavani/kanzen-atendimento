"""Testes do histórico de atendimentos por cliente e das sugestões de solicitantes."""

from conftest import VALID_CNPJS
from factories import create_ticket, make_client, make_description


def _history(client, headers, client_id, **params):
    response = client.get(f"/api/v1/clients/{client_id}/tickets", params=params, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_client_history_lists_only_that_client(client, operator_token, bearer):
    headers = bearer(operator_token)
    alpha = make_client(client, headers, legal_name="Alpha Ltda", cnpj=VALID_CNPJS[0])
    beta = make_client(client, headers, legal_name="Beta Ltda", cnpj=VALID_CNPJS[1])

    create_ticket(client, headers, alpha)
    create_ticket(client, headers, beta)
    second_alpha = create_ticket(client, headers, alpha)

    body = _history(client, headers, alpha)
    assert body["total"] == 2
    assert second_alpha["id"] in {t["id"] for t in body["items"]}
    assert all(t["client"]["id"] == alpha for t in body["items"])
    assert all(t["client"]["id"] != beta for t in body["items"])


def test_client_history_excludes_cancelled_by_default(client, operator_token, bearer):
    headers = bearer(operator_token)
    alpha = make_client(client, headers, cnpj=VALID_CNPJS[0])
    active = create_ticket(client, headers, alpha)
    cancelled = create_ticket(client, headers, alpha)
    client.post(
        f"/api/v1/tickets/{cancelled['id']}/cancel",
        json={"reason": "Cancelado para teste de histórico."},
        headers=headers,
    )

    body = _history(client, headers, alpha)
    assert [t["id"] for t in body["items"]] == [active["id"]]

    body = _history(client, headers, alpha, include_cancelled=True)
    assert {t["id"] for t in body["items"]} == {active["id"], cancelled["id"]}


def test_client_history_explicit_status_filter_includes_cancelled(client, operator_token, bearer):
    headers = bearer(operator_token)
    alpha = make_client(client, headers, cnpj=VALID_CNPJS[0])
    cancelled = create_ticket(client, headers, alpha)
    client.post(
        f"/api/v1/tickets/{cancelled['id']}/cancel",
        json={"reason": "Cancelado para teste."},
        headers=headers,
    )

    body = _history(client, headers, alpha, status="CANCELLED")
    assert [t["id"] for t in body["items"]] == [cancelled["id"]]


def test_client_history_search_and_filters(client, operator_token, bearer):
    headers = bearer(operator_token)
    alpha = make_client(client, headers, cnpj=VALID_CNPJS[0])
    danfe = create_ticket(
        client,
        headers,
        alpha,
        requester="Ana Costa",
        description=make_description("Erro ao emitir DANFE."),
        label="DUVIDA",
    )
    create_ticket(
        client,
        headers,
        alpha,
        requester="Bruno Lima",
        description=make_description("Ajuste de tela."),
        label="CORRECAO",
    )

    body = _history(client, headers, alpha, search="DANFE")
    assert [t["id"] for t in body["items"]] == [danfe["id"]]

    body = _history(client, headers, alpha, label="CORRECAO")
    assert len(body["items"]) == 1

    body = _history(client, headers, alpha, search="Bruno", label="DUVIDA")
    assert body["items"] == []


def test_client_history_unknown_client(client, operator_token, bearer):
    headers = bearer(operator_token)
    response = client.get(
        "/api/v1/clients/00000000-0000-0000-0000-000000000000/tickets", headers=headers
    )
    assert response.status_code == 404


def test_client_history_requires_authentication(client):
    response = client.get("/api/v1/clients/00000000-0000-0000-0000-000000000000/tickets")
    assert response.status_code == 401


# ---------------------------------------------------------------------------
# Sugestões de solicitantes
# ---------------------------------------------------------------------------


def _suggest(client, headers, client_id, **params):
    response = client.get(f"/api/v1/clients/{client_id}/requesters", params=params, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["items"]


def test_requester_suggestions_are_deduplicated(client, operator_token, bearer):
    headers = bearer(operator_token)
    alpha = make_client(client, headers, cnpj=VALID_CNPJS[0])
    create_ticket(client, headers, alpha, requester="João da Silva")
    create_ticket(client, headers, alpha, requester="joão da silva")
    create_ticket(client, headers, alpha, requester="Maria Souza")

    items = _suggest(client, headers, alpha)
    lowered = [item.lower() for item in items]
    # "João da Silva" e "joão da silva" são o mesmo solicitante: deduplica.
    assert len(lowered) == len(set(lowered))
    assert len(items) == 2
    assert "Maria Souza" in items


def test_requester_suggestions_partial_case_insensitive(client, operator_token, bearer):
    headers = bearer(operator_token)
    alpha = make_client(client, headers, cnpj=VALID_CNPJS[0])
    create_ticket(client, headers, alpha, requester="João da Silva")
    create_ticket(client, headers, alpha, requester="Maria Souza")

    items = _suggest(client, headers, alpha, q="jo")
    assert items == ["João da Silva"]

    items = _suggest(client, headers, alpha, q="SOUZA")
    assert items == ["Maria Souza"]


def test_requester_suggestions_scoped_to_client(client, operator_token, bearer):
    headers = bearer(operator_token)
    alpha = make_client(client, headers, cnpj=VALID_CNPJS[0])
    beta = make_client(client, headers, cnpj=VALID_CNPJS[1])
    create_ticket(client, headers, alpha, requester="João da Silva")
    create_ticket(client, headers, beta, requester="Carlos Prado")

    assert _suggest(client, headers, alpha) == ["João da Silva"]
    assert _suggest(client, headers, beta) == ["Carlos Prado"]


def test_requester_suggestions_limit(client, operator_token, bearer):
    headers = bearer(operator_token)
    alpha = make_client(client, headers, cnpj=VALID_CNPJS[0])
    for index in range(6):
        create_ticket(client, headers, alpha, requester=f"Solicitante {index}")

    assert len(_suggest(client, headers, alpha, limit=3)) == 3
    assert len(_suggest(client, headers, alpha, limit=50)) == 6


def test_requester_suggestions_sorted_alphabetically(client, operator_token, bearer):
    headers = bearer(operator_token)
    alpha = make_client(client, headers, cnpj=VALID_CNPJS[0])
    create_ticket(client, headers, alpha, requester="Zilda Nunes")
    create_ticket(client, headers, alpha, requester="ana campos")

    assert _suggest(client, headers, alpha) == ["ana campos", "Zilda Nunes"]


def test_requester_suggestions_unknown_client(client, operator_token, bearer):
    headers = bearer(operator_token)
    response = client.get(
        "/api/v1/clients/00000000-0000-0000-0000-000000000000/requesters", headers=headers
    )
    assert response.status_code == 404
