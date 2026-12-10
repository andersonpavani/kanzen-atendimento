"""Testes da pesquisa global e dos filtros de atendimentos."""

from datetime import UTC, datetime

from conftest import VALID_CNPJS
from factories import create_ticket, make_client, make_description

TODAY = datetime.now(UTC).date().isoformat()


def _setup(client, headers):
    """Dois clientes e três atendimentos com conteúdo diverso."""
    alpha = make_client(
        client, headers, legal_name="Alpha Comércio Ltda", trade_name="Alpha", cnpj="11222333000181"
    )
    beta = make_client(
        client,
        headers,
        legal_name="Beta Indústria S.A.",
        trade_name="Beta",
        cnpj=VALID_CNPJS[1],
    )
    first = create_ticket(
        client,
        headers,
        alpha,
        requester="João da Silva",
        description=make_description("Falha na emissão de DANFE."),
        label="DUVIDA",
    )
    second = create_ticket(
        client,
        headers,
        beta,
        requester="Maria Souza",
        description=make_description("Solicitação de evolução no relatório."),
        label="EVOLUCAO_URGENTE",
    )
    third = create_ticket(
        client,
        headers,
        alpha,
        requester="João Pedro",
        description=make_description("Correção de validação de CNPJ."),
        label="CORRECAO",
    )
    return alpha, beta, first, second, third


def _search(client, headers, **params):
    response = client.get("/api/v1/tickets", params=params, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_search_by_number(client, operator_token, bearer):
    headers = bearer(operator_token)
    _, _, first, _, _ = _setup(client, headers)
    body = _search(client, headers, search=first["number"])
    assert [t["id"] for t in body["items"]] == [first["id"]]

    # Trecho do número também encontra (pesquisa parcial).
    body = _search(client, headers, search=first["number"][-6:])
    assert first["id"] in [t["id"] for t in body["items"]]


def test_search_by_legal_name(client, operator_token, bearer):
    headers = bearer(operator_token)
    _setup(client, headers)
    body = _search(client, headers, search="Indústria")
    numbers = [t["number"] for t in body["items"]]
    assert len(numbers) == 1

    body = _search(client, headers, search="alpha")
    assert len(body["items"]) == 2  # busca não diferencia maiúsculas/minúsculas


def test_search_by_trade_name(client, operator_token, bearer):
    headers = bearer(operator_token)
    _setup(client, headers)
    body = _search(client, headers, search="Beta")
    assert len(body["items"]) == 1


def test_search_by_cnpj(client, operator_token, bearer):
    """CNPJ pesquisado com ou sem máscara encontra o cliente correto."""
    headers = bearer(operator_token)
    _, _, _, second, _ = _setup(client, headers)

    body = _search(client, headers, search=VALID_CNPJS[1])
    assert [t["id"] for t in body["items"]] == [second["id"]]

    body = _search(client, headers, search="04.252.011/0001-10")
    assert [t["id"] for t in body["items"]] == [second["id"]]


def test_search_by_requester(client, operator_token, bearer):
    headers = bearer(operator_token)
    _, _, first, _, third = _setup(client, headers)
    body = _search(client, headers, search="João")
    assert {t["id"] for t in body["items"]} == {first["id"], third["id"]}


def test_search_by_description_text(client, operator_token, bearer):
    """A descrição é JSONB — a pesquisa encontra o texto do documento Tiptap."""
    headers = bearer(operator_token)
    _, _, first, second, _ = _setup(client, headers)

    body = _search(client, headers, search="DANFE")
    assert [t["id"] for t in body["items"]] == [first["id"]]

    body = _search(client, headers, search="relatório")
    assert [t["id"] for t in body["items"]] == [second["id"]]


def test_search_does_not_match_serialized_json(client, operator_token, bearer):
    """Não é pesquisa ingênua sobre o JSON serializado."""
    headers = bearer(operator_token)
    _setup(client, headers)
    # Chaves internas do documento Tiptap não aparecem no texto pesquisável.
    body = _search(client, headers, search='"type":"paragraph"')
    assert body["items"] == []
    body = _search(client, headers, search="paragraph")
    assert body["items"] == []


def test_search_returns_empty_for_no_match(client, operator_token, bearer):
    headers = bearer(operator_token)
    _setup(client, headers)
    body = _search(client, headers, search="inexistente-xyz")
    assert body["items"] == []
    assert body["total"] == 0


def test_search_requires_authentication(client):
    assert client.get("/api/v1/tickets", params={"search": "x"}).status_code == 401


def test_filter_by_label(client, operator_token, bearer):
    headers = bearer(operator_token)
    _setup(client, headers)
    body = _search(client, headers, label="CORRECAO")
    assert len(body["items"]) == 1
    assert body["items"][0]["label"] == "CORRECAO"


def test_filter_by_client(client, operator_token, bearer):
    headers = bearer(operator_token)
    alpha, beta, _, _, _ = _setup(client, headers)
    body = _search(client, headers, client_id=beta)
    assert len(body["items"]) == 1
    body = _search(client, headers, client_id=alpha)
    assert len(body["items"]) == 2


def test_filter_by_assignee_and_status(client, operator_token, bearer):
    headers = bearer(operator_token)
    _, _, first, _, _ = _setup(client, headers)
    operator = client.get("/api/v1/auth/me", headers=headers).json()

    body = _search(client, headers, assignee_id=operator["id"])
    assert body["items"] == []

    response = client.put(
        f"/api/v1/tickets/{first['id']}",
        json={
            "client_id": first["client"]["id"],
            "requester": first["requester"],
            "description": first["description"],
            "label": first["label"],
            "assignee_id": operator["id"],
        },
        headers=headers,
    )
    assert response.status_code == 200

    body = _search(client, headers, assignee_id=operator["id"])
    assert [t["id"] for t in body["items"]] == [first["id"]]

    body = _search(client, headers, status="BACKLOG")
    assert body["total"] == 3


def test_filter_by_created_date(client, operator_token, bearer):
    headers = bearer(operator_token)
    _setup(client, headers)
    body = _search(client, headers, created_from=TODAY, created_to=TODAY)
    assert body["total"] == 3
    body = _search(client, headers, created_from="1990-01-01", created_to="1990-01-02")
    assert body["total"] == 0


def test_filters_are_combinable(client, operator_token, bearer):
    headers = bearer(operator_token)
    alpha, _, _, _, third = _setup(client, headers)
    body = _search(client, headers, client_id=alpha, label="CORRECAO")
    assert [t["id"] for t in body["items"]] == [third["id"]]


def test_pagination(client, operator_token, bearer):
    headers = bearer(operator_token)
    _setup(client, headers)
    page1 = _search(client, headers, page=1, limit=2)
    page2 = _search(client, headers, page=2, limit=2)
    assert page1["total"] == 3
    assert page1["pages"] == 2
    assert len(page1["items"]) == 2
    assert len(page2["items"]) == 1
    ids = [t["id"] for t in page1["items"]] + [t["id"] for t in page2["items"]]
    assert len(set(ids)) == 3


def test_ordering(client, operator_token, bearer):
    headers = bearer(operator_token)
    _, _, first, _, _ = _setup(client, headers)

    asc = _search(client, headers, sort="number")
    desc = _search(client, headers, sort="-number")
    assert [t["number"] for t in asc["items"]] == sorted(t["number"] for t in asc["items"])
    assert [t["number"] for t in desc["items"]] == [t["number"] for t in reversed(asc["items"])]

    newest = _search(client, headers, sort="-created_at")
    assert [t["id"] for t in newest["items"]][0] == newest["items"][0]["id"]
    assert first["id"] in [t["id"] for t in newest["items"]]


def test_invalid_sort_falls_back_to_creation_date(client, operator_token, bearer):
    headers = bearer(operator_token)
    _setup(client, headers)
    body = _search(client, headers, sort="anything_bad")
    assert body["total"] == 3
