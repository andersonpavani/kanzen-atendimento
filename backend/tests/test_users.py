"""Testes de gerenciamento de usuários."""

from conftest import ADMIN_EMAIL


def _create_user(client, headers, **overrides):
    payload = {
        "name": "Novo Usuário",
        "email": "novo.usuario@kanzen.dev",
        "password": "SenhaForte123!",
        "role": "OPERATOR",
    }
    payload.update(overrides)
    return client.post("/api/v1/users", json=payload, headers=headers)


# ---------------------------------------------------------------------------
# Criação
# ---------------------------------------------------------------------------


def test_admin_creates_user(client, admin_token, bearer):
    response = _create_user(client, bearer(admin_token))
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Novo Usuário"
    assert body["email"] == "novo.usuario@kanzen.dev"
    assert body["role"] == "OPERATOR"
    assert body["is_active"] is True
    # Nunca expor o hash da senha.
    assert "password" not in response.text
    assert "password_hash" not in response.text


def test_operator_cannot_create_user(client, operator_token, bearer):
    response = _create_user(client, bearer(operator_token))
    assert response.status_code == 403
    assert response.json()["detail"] == "Acesso restrito a administradores."


def test_create_user_requires_authentication(client, admin_user):
    response = _create_user(client, {})
    assert response.status_code == 401


def test_create_user_duplicate_email(client, admin_token, bearer):
    assert _create_user(client, bearer(admin_token)).status_code == 201
    response = _create_user(client, bearer(admin_token))
    assert response.status_code == 409
    assert response.json()["detail"] == "E-mail já cadastrado."


def test_create_user_normalizes_email(client, admin_token, bearer):
    response = _create_user(client, bearer(admin_token), email="  Novo.Usuario@KANZEN.dev ")
    assert response.status_code == 201
    assert response.json()["email"] == "novo.usuario@kanzen.dev"


def test_create_user_invalid_payload(client, admin_token, bearer):
    response = _create_user(client, bearer(admin_token), email="invalido", password="123")
    assert response.status_code == 422


def test_create_user_minimal_password(client, admin_token, bearer):
    """Única exigência de senha: tamanho mínimo de 4 caracteres."""
    response = _create_user(client, bearer(admin_token), password="abcd")
    assert response.status_code == 201

    # Abaixo do mínimo continua rejeitado.
    response = _create_user(client, bearer(admin_token), email="tres@kanzen.dev", password="abc")
    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Consulta e listagem
# ---------------------------------------------------------------------------


def test_list_users(client, admin_token, bearer):
    response = client.get("/api/v1/users", headers=bearer(admin_token))
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 1
    assert len(body["items"]) >= 1
    emails = {item["email"] for item in body["items"]}
    assert ADMIN_EMAIL in emails


def test_get_user_by_id(client, admin_token, bearer, admin_user):
    response = client.get(f"/api/v1/users/{admin_user.id}", headers=bearer(admin_token))
    assert response.status_code == 200
    assert response.json()["id"] == str(admin_user.id)


def test_get_unknown_user(client, admin_token, bearer):
    response = client.get(
        "/api/v1/users/00000000-0000-0000-0000-000000000000", headers=bearer(admin_token)
    )
    assert response.status_code == 404


def test_list_users_pagination(client, admin_token, bearer):
    for index in range(3):
        _create_user(
            client,
            bearer(admin_token),
            email=f"paginado{index}@kanzen.dev",
            name=f"Paginado {index}",
        )

    response = client.get("/api/v1/users?page=1&limit=2", headers=bearer(admin_token))
    body = response.json()
    assert body["page"] == 1
    assert body["limit"] == 2
    assert body["total"] >= 4  # admin + operador + 3 criados
    assert body["pages"] >= 2
    assert len(body["items"]) == 2


def test_list_users_filter_by_role(client, admin_token, bearer, operator_user):
    response = client.get("/api/v1/users?role=OPERATOR", headers=bearer(admin_token))
    assert response.status_code == 200
    assert all(item["role"] == "OPERATOR" for item in response.json()["items"])


def test_list_users_search(client, admin_token, bearer, admin_user):
    response = client.get(
        f"/api/v1/users?search={admin_user.email.split('@')[0]}", headers=bearer(admin_token)
    )
    assert response.status_code == 200
    emails = {item["email"] for item in response.json()["items"]}
    assert ADMIN_EMAIL in emails


def test_operator_can_list_users(client, operator_token, bearer):
    response = client.get("/api/v1/users", headers=bearer(operator_token))
    assert response.status_code == 200


# ---------------------------------------------------------------------------
# Edição
# ---------------------------------------------------------------------------


def test_admin_updates_user(client, admin_token, bearer):
    created = _create_user(client, bearer(admin_token)).json()

    response = client.put(
        f"/api/v1/users/{created['id']}",
        json={
            "name": "Usuário Editado",
            "email": "editado@kanzen.dev",
            "role": "ADMIN",
            "password": "NovaSenha123!",
        },
        headers=bearer(admin_token),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Usuário Editado"
    assert body["email"] == "editado@kanzen.dev"
    assert body["role"] == "ADMIN"

    # Senha alterada: login com a nova senha funciona.
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "editado@kanzen.dev", "password": "NovaSenha123!"},
    )
    assert login.status_code == 200


def test_operator_cannot_update_user(client, admin_token, operator_token, bearer):
    created = _create_user(client, bearer(admin_token)).json()
    response = client.put(
        f"/api/v1/users/{created['id']}",
        json={"name": "Tentativa", "email": "editado@kanzen.dev", "role": "OPERATOR"},
        headers=bearer(operator_token),
    )
    assert response.status_code == 403


def test_update_user_duplicate_email(client, admin_token, bearer):
    first = _create_user(client, bearer(admin_token), email="primeiro@kanzen.dev").json()
    _create_user(client, bearer(admin_token), email="segundo@kanzen.dev")

    response = client.put(
        f"/api/v1/users/{first['id']}",
        json={
            "name": "Primeiro",
            "email": "segundo@kanzen.dev",
            "role": "OPERATOR",
        },
        headers=bearer(admin_token),
    )
    assert response.status_code == 409


# ---------------------------------------------------------------------------
# Ativação / desativação
# ---------------------------------------------------------------------------


def test_admin_deactivates_user(client, admin_token, bearer):
    created = _create_user(client, bearer(admin_token)).json()

    response = client.patch(
        f"/api/v1/users/{created['id']}/status",
        json={"is_active": False},
        headers=bearer(admin_token),
    )
    assert response.status_code == 200
    assert response.json()["is_active"] is False

    # Usuário desativado não consegue autenticar.
    login = client.post(
        "/api/v1/auth/login",
        json={"email": created["email"], "password": "SenhaForte123!"},
    )
    assert login.status_code == 401


def test_reactivate_user(client, admin_token, bearer):
    created = _create_user(client, bearer(admin_token)).json()
    client.patch(
        f"/api/v1/users/{created['id']}/status",
        json={"is_active": False},
        headers=bearer(admin_token),
    )
    response = client.patch(
        f"/api/v1/users/{created['id']}/status",
        json={"is_active": True},
        headers=bearer(admin_token),
    )
    assert response.status_code == 200
    assert response.json()["is_active"] is True


def test_cannot_deactivate_last_admin(client, admin_token, bearer, admin_user):
    """O último administrador ativo não pode ser desativado."""
    response = client.patch(
        f"/api/v1/users/{admin_user.id}/status",
        json={"is_active": False},
        headers=bearer(admin_token),
    )
    assert response.status_code == 409
    assert "último administrador" in response.json()["detail"]


def test_can_deactivate_admin_when_another_exists(client, admin_token, bearer, admin_user):
    second = _create_user(
        client, bearer(admin_token), email="admin2@kanzen.dev", role="ADMIN"
    ).json()
    response = client.patch(
        f"/api/v1/users/{admin_user.id}/status",
        json={"is_active": False},
        headers=bearer(admin_token),
    )
    assert response.status_code == 200
    assert second["role"] == "ADMIN"


def test_cannot_demote_last_admin(client, admin_token, bearer, admin_user):
    """O último administrador não pode ter o perfil removido."""
    response = client.put(
        f"/api/v1/users/{admin_user.id}",
        json={"name": admin_user.name, "email": ADMIN_EMAIL, "role": "OPERATOR"},
        headers=bearer(admin_token),
    )
    assert response.status_code == 409


def test_inactive_admin_cannot_perform_admin_operations(client, admin_token, bearer, admin_user):
    """Usuário inativo não pode executar operações administrativas."""
    second = _create_user(
        client, bearer(admin_token), email="admin3@kanzen.dev", role="ADMIN"
    ).json()

    # Segundo admin entra e é desativado pelo primeiro.
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin3@kanzen.dev", "password": "SenhaForte123!"},
    )
    assert login.status_code == 200
    second_token = login.json()["access_token"]

    response = client.patch(
        f"/api/v1/users/{second['id']}/status",
        json={"is_active": False},
        headers=bearer(admin_token),
    )
    assert response.status_code == 200

    # Agora o segundo admin (inativo) tenta operar com o token ainda válido.
    denied = _create_user(client, bearer(second_token), email="bloqueado@kanzen.dev")
    assert denied.status_code == 403
    assert denied.json()["detail"] == "Usuário inativo."
