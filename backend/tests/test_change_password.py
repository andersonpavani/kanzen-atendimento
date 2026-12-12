"""Testes da troca de senha do próprio usuário autenticado."""

from conftest import ADMIN_EMAIL, ADMIN_PASSWORD, OPERATOR_EMAIL, OPERATOR_PASSWORD


def _change(client, token, current, new):
    return client.post(
        "/api/v1/auth/change-password",
        json={"current_password": current, "new_password": new},
        headers={"Authorization": f"Bearer {token}"},
    )


def _login(client, email, password):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_change_password_requires_authentication(client):
    response = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "x", "new_password": "NovaSenha123"},
    )
    assert response.status_code == 401


def test_change_password_wrong_current_password(client, admin_token):
    response = _change(client, admin_token, "senha-errada", "NovaSenha123")
    assert response.status_code == 422
    assert response.json()["detail"] == "Senha atual incorreta."
    # A senha antiga continua válida.
    assert _login(client, ADMIN_EMAIL, ADMIN_PASSWORD).status_code == 200


def test_change_password_success_and_revokes_sessions(client, admin_token):
    assert _login(client, ADMIN_EMAIL, ADMIN_PASSWORD).status_code == 200
    old_cookie = client.cookies.get("kanzen_refresh")
    assert old_cookie

    response = _change(client, admin_token, ADMIN_PASSWORD, "NovaSenha123!")
    assert response.status_code == 204
    assert "Max-Age=0" in response.headers.get("set-cookie", "")

    # Senha antiga não autentica mais; a nova sim.
    assert _login(client, ADMIN_EMAIL, ADMIN_PASSWORD).status_code == 401
    assert _login(client, ADMIN_EMAIL, "NovaSenha123!").status_code == 200

    # Mesmo o refresh token emitido antes da troca foi revogado.
    client.cookies.set("kanzen_refresh", old_cookie)
    assert client.post("/api/v1/auth/refresh").status_code == 401


def test_change_password_rejects_same_password(client, admin_token):
    response = _change(client, admin_token, ADMIN_PASSWORD, ADMIN_PASSWORD)
    assert response.status_code == 422
    assert response.json()["detail"] == "A nova senha deve ser diferente da senha atual."


def test_change_password_validates_new_password_length(client, admin_token):
    response = _change(client, admin_token, ADMIN_PASSWORD, "abc")
    assert response.status_code == 422


def test_operator_can_change_own_password(client, operator_token):
    response = _change(client, operator_token, OPERATOR_PASSWORD, "OperNova123!")
    assert response.status_code == 204

    assert _login(client, OPERATOR_EMAIL, OPERATOR_PASSWORD).status_code == 401
    assert _login(client, OPERATOR_EMAIL, "OperNova123!").status_code == 200
