from httpx import AsyncClient

from app.models.user import User
from tests.conftest import AuthHeaders, UserFactory


async def test_user_list_requires_admin_and_supports_filters(
    client: AsyncClient,
    admin: User,
    agent: User,
    requester: User,
    auth_headers: AuthHeaders,
) -> None:
    headers = auth_headers(requester)
    forbidden = await client.get("/api/v1/users", headers=headers)
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "insufficient_role"

    response = await client.get(
        "/api/v1/users",
        headers=auth_headers(admin),
        params={"role": "agent", "q": "客服", "page_size": 10},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["email"] == agent.email


async def test_staff_list_is_available_for_assignment(
    client: AsyncClient,
    admin: User,
    agent: User,
    requester: User,
    auth_headers: AuthHeaders,
) -> None:
    response = await client.get("/api/v1/users/staff", headers=auth_headers(agent))
    assert response.status_code == 200
    emails = {item["email"] for item in response.json()}
    assert admin.email in emails
    assert agent.email in emails
    assert requester.email not in emails

    forbidden = await client.get("/api/v1/users/staff", headers=auth_headers(requester))
    assert forbidden.status_code == 403


async def test_role_change_takes_effect_without_reissuing_token(
    client: AsyncClient,
    admin: User,
    requester: User,
    auth_headers: AuthHeaders,
) -> None:
    old_token_headers = auth_headers(requester)  # type: ignore[operator]
    assert (await client.get("/api/v1/users", headers=old_token_headers)).status_code == 403

    promoted = await client.patch(
        f"/api/v1/users/{requester.id}",
        headers=auth_headers(admin),
        json={"role": "admin"},
    )
    assert promoted.status_code == 200
    assert promoted.json()["role"] == "admin"

    # JWT 中的旧 claim 仍是 requester，但授权读数据库，因此立即拥有新权限
    after = await client.get("/api/v1/users", headers=old_token_headers)
    assert after.status_code == 200


async def test_admin_cannot_deactivate_self(
    client: AsyncClient, admin: User, auth_headers: AuthHeaders
) -> None:
    response = await client.patch(
        f"/api/v1/users/{admin.id}",
        headers=auth_headers(admin),
        json={"is_active": False},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "self_management_forbidden"


async def test_deactivated_user_token_is_rejected(
    client: AsyncClient,
    admin: User,
    user_factory: UserFactory,
    auth_headers: AuthHeaders,
) -> None:
    victim = await user_factory(email="victim@example.com")
    headers = auth_headers(victim)  # type: ignore[operator]
    assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 200

    updated = await client.patch(
        f"/api/v1/users/{victim.id}",
        headers=auth_headers(admin),
        json={"is_active": False},
    )
    assert updated.status_code == 200
    assert updated.json()["is_active"] is False

    rejected = await client.get("/api/v1/auth/me", headers=headers)
    assert rejected.status_code == 401
    assert rejected.json()["error"]["code"] == "user_inactive"


async def test_update_rejects_null_and_unknown_fields(
    client: AsyncClient, admin: User, requester: User, auth_headers: AuthHeaders
) -> None:
    headers = auth_headers(admin)  # type: ignore[operator]
    null_role = await client.patch(
        f"/api/v1/users/{requester.id}", headers=headers, json={"role": None}
    )
    assert null_role.status_code == 422

    unknown = await client.patch(
        f"/api/v1/users/{requester.id}", headers=headers, json={"password": "hacked"}
    )
    assert unknown.status_code == 422

    missing = await client.get("/api/v1/users/99999", headers=headers)
    assert missing.status_code == 404
