from httpx import AsyncClient

from tests.conftest import TEST_PASSWORD, UserFactory


async def test_register_login_and_me(client: AsyncClient) -> None:
    register = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "Alice@Example.com",
            "full_name": "Alice",
            "password": TEST_PASSWORD,
            "role": "admin",  # 未声明字段必须被拒绝，防止越权注册管理员
        },
    )
    assert register.status_code == 422
    assert register.json()["error"]["code"] == "validation_error"

    register = await client.post(
        "/api/v1/auth/register",
        json={"email": "Alice@Example.com", "full_name": "Alice", "password": TEST_PASSWORD},
    )
    assert register.status_code == 201
    body = register.json()
    assert body["email"] == "alice@example.com"
    assert body["role"] == "requester"
    assert "password" not in body
    assert "hashed_password" not in body

    login = await client.post(
        "/api/v1/auth/token",
        data={"username": "alice@example.com", "password": TEST_PASSWORD},
    )
    assert login.status_code == 200
    tokens = login.json()
    assert tokens["token_type"] == "bearer"
    assert tokens["expires_in"] == 30 * 60

    me = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )
    assert me.status_code == 200
    assert me.json()["full_name"] == "Alice"


async def test_duplicate_email_and_weak_password_do_not_leak_input(client: AsyncClient) -> None:
    payload = {"email": "bob@example.com", "full_name": "Bob", "password": TEST_PASSWORD}
    first = await client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201

    duplicate = await client.post("/api/v1/auth/register", json=payload)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "email_already_registered"

    weak_password = "alllowercase1"
    weak = await client.post(
        "/api/v1/auth/register",
        json={"email": "weak@example.com", "full_name": "Weak", "password": weak_password},
    )
    assert weak.status_code == 422
    # 错误详情不能回显原始密码
    assert weak_password not in weak.text


async def test_refresh_token_and_token_type_are_enforced(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "refresh@example.com", "full_name": "Refresh", "password": TEST_PASSWORD},
    )
    login = await client.post(
        "/api/v1/auth/token",
        data={"username": "refresh@example.com", "password": TEST_PASSWORD},
    )
    tokens = login.json()

    refreshed = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"] != tokens["access_token"]

    # access token 不能当 refresh token 用
    wrong_type = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["access_token"]}
    )
    assert wrong_type.status_code == 401
    assert wrong_type.json()["error"]["code"] == "invalid_token_type"


async def test_unauthenticated_error_envelope_and_request_id(client: AsyncClient) -> None:
    response = await client.get("/api/v1/auth/me", headers={"X-Request-ID": "req-12345678"})
    assert response.status_code == 401
    assert response.headers["X-Request-ID"] == "req-12345678"
    error = response.json()["error"]
    assert error["code"] == "authentication_required"
    assert error["request_id"] == "req-12345678"
    assert response.headers["WWW-Authenticate"] == "Bearer"


async def test_inactive_user_cannot_login(client: AsyncClient, user_factory: UserFactory) -> None:
    user = await user_factory(email="inactive@example.com", is_active=False)
    response = await client.post(
        "/api/v1/auth/token",
        data={"username": user.email, "password": TEST_PASSWORD},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "user_inactive"


async def test_change_password(client: AsyncClient) -> None:
    email = "change-password@example.com"
    new_password = "BrandNewPass456!"
    await client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "改密用户", "password": TEST_PASSWORD},
    )
    login = await client.post(
        "/api/v1/auth/token", data={"username": email, "password": TEST_PASSWORD}
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    wrong = await client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "WrongPass123!", "new_password": new_password},
    )
    assert wrong.status_code == 422
    assert wrong.json()["error"]["code"] == "invalid_current_password"

    changed = await client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": TEST_PASSWORD, "new_password": new_password},
    )
    assert changed.status_code == 200

    old_login = await client.post(
        "/api/v1/auth/token", data={"username": email, "password": TEST_PASSWORD}
    )
    assert old_login.status_code == 401
    new_login = await client.post(
        "/api/v1/auth/token", data={"username": email, "password": new_password}
    )
    assert new_login.status_code == 200
