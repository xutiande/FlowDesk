from typing import Any

from httpx import AsyncClient

from app.models.user import User
from tests.conftest import AuthHeaders, UserFactory


def ticket_payload(title: str) -> dict[str, Any]:
    return {
        "title": title,
        "description": "用于验证工单统计接口的测试数据。",
        "priority": "medium",
    }


async def create_ticket(
    client: AsyncClient, headers: dict[str, str], title: str
) -> dict[str, Any]:
    response = await client.post("/api/v1/tickets", headers=headers, json=ticket_payload(title))
    assert response.status_code == 201, response.text
    return response.json()


async def test_stats_route_and_zero_keys(
    client: AsyncClient,
    user_factory: UserFactory,
    auth_headers: AuthHeaders,
) -> None:
    user = await user_factory(email="stats-empty@example.com")
    response = await client.get("/api/v1/tickets/stats", headers=auth_headers(user))

    # 路由必须先匹配 /stats，而不是被 /{ticket_id} 捕获成 422
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 0
    assert body["by_status"] == {
        "open": 0,
        "in_progress": 0,
        "resolved": 0,
        "closed": 0,
        "cancelled": 0,
    }
    assert body["by_priority"] == {
        "low": 0,
        "medium": 0,
        "high": 0,
        "urgent": 0,
    }
    assert body["unassigned"] == 0
    assert body["assigned_to_me"] == 0


async def test_stats_scope_and_unassigned_for_staff(
    client: AsyncClient,
    admin: User,
    requester: User,
    user_factory: UserFactory,
    auth_headers: AuthHeaders,
) -> None:
    other = await user_factory(email="stats-other@example.com")
    await create_ticket(client, auth_headers(requester), "统计测试工单一")
    await create_ticket(client, auth_headers(requester), "统计测试工单二")
    await create_ticket(client, auth_headers(other), "统计测试工单三")

    requester_stats = await client.get(
        "/api/v1/tickets/stats", headers=auth_headers(requester)
    )
    assert requester_stats.status_code == 200
    assert requester_stats.json()["total"] == 2
    assert requester_stats.json()["unassigned"] == 2

    admin_stats = await client.get("/api/v1/tickets/stats", headers=auth_headers(admin))
    assert admin_stats.status_code == 200
    body = admin_stats.json()
    assert body["total"] == 3
    assert body["by_status"]["open"] == 3
    assert body["unassigned"] == 3
    assert body["total"] == sum(body["by_status"].values())


async def test_stats_active_assignment(
    client: AsyncClient,
    agent: User,
    requester: User,
    auth_headers: AuthHeaders,
) -> None:
    ticket = await create_ticket(client, auth_headers(requester), "统计指派测试工单")
    updated = await client.patch(
        f"/api/v1/tickets/{ticket['id']}",
        headers=auth_headers(agent),
        json={"status": "in_progress", "assignee_id": agent.id, "version": 1},
    )
    assert updated.status_code == 200, updated.text

    response = await client.get("/api/v1/tickets/stats", headers=auth_headers(agent))
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["by_status"]["in_progress"] == 1
    assert body["unassigned"] == 0
    assert body["assigned_to_me"] == 1
