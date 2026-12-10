"""Testes de cadastro de clientes (inclui validação de CNPJ)."""

from conftest import VALID_CNPJS


def _create_client(client, headers, **overrides):
    payload = {
        "legal_name": "Empresa Exemplo Ltda",
        "trade_name": "Empresa Exemplo",
        "cnpj": VALID_CNPJS[0],
    }
    payload.update(overrides)
    return client.post("/api/v1/clients", json=payload, headers=headers)


# ---------------------------------------------------------------------------
# Cadastro
# ---------------------------------------------------------------------------


def test_create_valid_client(client, operator_token, bearer):
    response = _create_client(client, bearer(operator_token))
    assert response.status_code == 201
    body = response.json()
    assert body["legal_name"] == "Empresa Exemplo Ltda"
    assert body["trade_name"] == "Empresa Exemplo"
    assert body["is_active"] is True
    assert len(body["cnpj"]) == 14


def test_create_client_normalizes_formatted_cnpj(client, operator_token, bearer):
    response = _create_client(client, bearer(operator_token), cnpj="11.222.333/0001-81")
    assert response.status_code == 201
    assert response.json()["cnpj"] == "11222333000181"


def test_create_client_invalid_check_digits(client, operator_token, bearer):
    response = _create_client(client, bearer(operator_token), cnpj="11222333000182")
    assert response.status_code == 422


def test_create_client_repeated_digits(client, operator_token, bearer):
    response = _create_client(client, bearer(operator_token), cnpj="11111111111111")
    assert response.status_code == 422


def test_create_client_wrong_length(client, operator_token, bearer):
    response = _create_client(client, bearer(operator_token), cnpj="123")
    assert response.status_code == 422


def test_create_client_missing_legal_name(client, operator_token, bearer):
    response = _create_client(client, bearer(operator_token), legal_name="")
    assert response.status_code == 422


def test_create_client_trade_name_optional(client, operator_token, bearer):
    response = _create_client(client, bearer(operator_token), trade_name=None)
    assert response.status_code == 201
    assert response.json()["trade_name"] is None


def test_create_client_duplicate_cnpj(client, operator_token, bearer):
    assert _create_client(client, bearer(operator_token)).status_code == 201
    response = _create_client(client, bearer(operator_token), legal_name="Outra Empresa Ltda")
    assert response.status_code == 409
    assert "CNPJ" in response.json()["detail"]


def test_create_client_requires_authentication(client, admin_user):
    response = _create_client(client, {})
    assert response.status_code == 401


# ---------------------------------------------------------------------------
# Consulta e listagem
# ---------------------------------------------------------------------------


def test_get_client_by_id(client, operator_token, bearer):
    created = _create_client(client, bearer(operator_token)).json()
    response = client.get(f"/api/v1/clients/{created['id']}", headers=bearer(operator_token))
    assert response.status_code == 200
    assert response.json()["id"] == created["id"]


def test_get_unknown_client(client, operator_token, bearer):
    response = client.get(
        "/api/v1/clients/00000000-0000-0000-0000-000000000000", headers=bearer(operator_token)
    )
    assert response.status_code == 404


def test_list_clients_requires_authentication(client, admin_user):
    assert client.get("/api/v1/clients").status_code == 401


def test_search_by_legal_name(client, operator_token, bearer):
    _create_client(client, bearer(operator_token), legal_name="Alpha Comércio Ltda")
    _create_client(
        client,
        bearer(operator_token),
        legal_name="Beta Serviços Ltda",
        cnpj=VALID_CNPJS[1],
    )

    response = client.get("/api/v1/clients?search=alpha", headers=bearer(operator_token))
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["legal_name"] == "Alpha Comércio Ltda"


def test_search_by_trade_name(client, operator_token, bearer):
    _create_client(client, bearer(operator_token), trade_name="Loja Central")
    _create_client(
        client,
        bearer(operator_token),
        legal_name="Gamma Indústria Ltda",
        trade_name="Gamma",
        cnpj=VALID_CNPJS[2],
    )

    response = client.get("/api/v1/clients?search=central", headers=bearer(operator_token))
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["trade_name"] == "Loja Central"


def test_search_by_cnpj_with_formatting(client, operator_token, bearer):
    _create_client(client, bearer(operator_token))
    response = client.get("/api/v1/clients?search=11.222.333", headers=bearer(operator_token))
    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_filter_by_status(client, operator_token, bearer):
    first = _create_client(client, bearer(operator_token)).json()
    _create_client(
        client, bearer(operator_token), legal_name="Segunda Empresa Ltda", cnpj=VALID_CNPJS[3]
    )
    client.patch(
        f"/api/v1/clients/{first['id']}/status",
        json={"is_active": False},
        headers=bearer(operator_token),
    )

    inactive = client.get("/api/v1/clients?is_active=false", headers=bearer(operator_token))
    assert inactive.json()["total"] == 1
    assert inactive.json()["items"][0]["id"] == first["id"]

    active = client.get("/api/v1/clients?is_active=true", headers=bearer(operator_token))
    assert active.json()["total"] == 1
    assert active.json()["items"][0]["id"] != first["id"]


def test_pagination(client, operator_token, bearer):
    for index in range(5):
        _create_client(
            client,
            bearer(operator_token),
            legal_name=f"Empresa {index:02d} Ltda",
            cnpj=VALID_CNPJS[index],
        )

    page1 = client.get("/api/v1/clients?page=1&limit=2", headers=bearer(operator_token)).json()
    assert page1["page"] == 1
    assert page1["limit"] == 2
    assert page1["total"] == 5
    assert page1["pages"] == 3
    assert len(page1["items"]) == 2

    page3 = client.get("/api/v1/clients?page=3&limit=2", headers=bearer(operator_token)).json()
    assert len(page3["items"]) == 1


def test_sorting(client, operator_token, bearer):
    _create_client(client, bearer(operator_token), legal_name="Zeta Ltda", cnpj=VALID_CNPJS[4])
    _create_client(client, bearer(operator_token), legal_name="Aurora Ltda", cnpj=VALID_CNPJS[5])

    response = client.get("/api/v1/clients?sort=legal_name", headers=bearer(operator_token))
    names = [item["legal_name"] for item in response.json()["items"]]
    assert names == sorted(names)


def test_pagination_validation(client, operator_token, bearer):
    response = client.get("/api/v1/clients?limit=0", headers=bearer(operator_token))
    assert response.status_code == 422

    response = client.get("/api/v1/clients?page=0", headers=bearer(operator_token))
    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Atualização e status
# ---------------------------------------------------------------------------


def test_update_client(client, operator_token, bearer):
    created = _create_client(client, bearer(operator_token)).json()

    response = client.put(
        f"/api/v1/clients/{created['id']}",
        json={
            "legal_name": "Empresa Exemplo Renomeada Ltda",
            "trade_name": "Exemplo Renomeada",
            "cnpj": created["cnpj"],
        },
        headers=bearer(operator_token),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["legal_name"] == "Empresa Exemplo Renomeada Ltda"
    assert body["trade_name"] == "Exemplo Renomeada"
    assert body["id"] == created["id"]


def test_update_client_cannot_take_other_cnpj(client, operator_token, bearer):
    first = _create_client(client, bearer(operator_token)).json()
    second = _create_client(
        client, bearer(operator_token), legal_name="Segunda Ltda", cnpj=VALID_CNPJS[6]
    ).json()

    response = client.put(
        f"/api/v1/clients/{second['id']}",
        json={
            "legal_name": "Segunda Ltda",
            "trade_name": None,
            "cnpj": first["cnpj"],
        },
        headers=bearer(operator_token),
    )
    assert response.status_code == 409


def test_update_client_invalid_cnpj(client, operator_token, bearer):
    created = _create_client(client, bearer(operator_token)).json()
    response = client.put(
        f"/api/v1/clients/{created['id']}",
        json={"legal_name": created["legal_name"], "cnpj": "99999999999999"},
        headers=bearer(operator_token),
    )
    assert response.status_code == 422


def test_deactivate_client(client, operator_token, bearer):
    created = _create_client(client, bearer(operator_token)).json()

    response = client.patch(
        f"/api/v1/clients/{created['id']}/status",
        json={"is_active": False},
        headers=bearer(operator_token),
    )
    assert response.status_code == 200
    assert response.json()["is_active"] is False

    # Reativação.
    response = client.patch(
        f"/api/v1/clients/{created['id']}/status",
        json={"is_active": True},
        headers=bearer(operator_token),
    )
    assert response.json()["is_active"] is True
