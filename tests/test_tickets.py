from typing import Any

from httpx import AsyncClient

from app.models.user import User
from tests.conftest import AuthHeaders, UserFactory


def ticket_payload(title: str = "打印机无法连接", priority: str = "medium") -> dict[str, Any]:
    return {
        "title": title,
        "description": "办公室打印机离线，重启后仍然无法连接，需要协助排查。",
        "priority": priority,
    }


async def create_ticket(
    client: AsyncClient, headers: dict[str, str], title: str = "打印机无法连接"
) -> dict[str, Any]:
    response = await client.post("/api/v1/tickets", headers=headers, json=ticket_payload(title))
    assert response.status_code == 201, response.text
    return response.json()


async def test_ticket_visibility_is_scoped_by_role(
    client: AsyncClient,
    requester: User,
    agent: User,
    user_factory: UserFactory,
    auth_headers: AuthHeaders,
) -> None:
    ticket = await create_ticket(client, auth_headers(requester))
    assert ticket["status"] == "open"
    assert ticket["version"] == 1
    assert ticket["requester"]["id"] == requester.id

    other = await user_factory(email="other@example.com")
    other_headers = auth_headers(other)
    hidden = await client.get(f"/api/v1/tickets/{ticket['id']}", headers=other_headers)
    assert hidden.status_code == 404
    assert hidden.json()["error"]["code"] == "ticket_not_found"

    other_list = await client.get("/api/v1/tickets", headers=other_headers)
    assert other_list.json()["total"] == 0

    own_list = await client.get("/api/v1/tickets", headers=auth_headers(requester))
    assert own_list.json()["total"] == 1
    assert "description" not in own_list.json()["items"][0]

    staff_list = await client.get("/api/v1/tickets", headers=auth_headers(agent))
    assert staff_list.json()["total"] == 1


async def test_status_machine_and_assignment(
    client: AsyncClient,
    requester: User,
    agent: User,
    auth_headers: AuthHeaders,
) -> None:
    ticket = await create_ticket(client, auth_headers(requester))
    agent_headers = auth_headers(agent)

    invalid = await client.patch(
        f"/api/v1/tickets/{ticket['id']}",
        headers=agent_headers,
        json={"status": "closed"},
    )
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "invalid_status_transition"
    assert "in_progress" in invalid.json()["error"]["details"]["allowed_transitions"]

    started = await client.patch(
        f"/api/v1/tickets/{ticket['id']}",
        headers=agent_headers,
        json={"status": "in_progress", "assignee_id": agent.id, "version": 1},
    )
    assert started.status_code == 200, started.text
    assert started.json()["status"] == "in_progress"
    assert started.json()["assignee"]["id"] == agent.id
    assert started.json()["version"] == 2

    resolved = await client.patch(
        f"/api/v1/tickets/{ticket['id']}",
        headers=agent_headers,
        json={"status": "resolved", "version": 2},
    )
    assert resolved.status_code == 200
    closed = await client.patch(
        f"/api/v1/tickets/{ticket['id']}",
        headers=agent_headers,
        json={"status": "closed", "version": 3},
    )
    assert closed.status_code == 200
    assert closed.json()["closed_at"] is not None


async def test_requester_limited_update_permissions(
    client: AsyncClient,
    requester: User,
    agent: User,
    auth_headers: AuthHeaders,
) -> None:
    ticket = await create_ticket(client, auth_headers(requester))
    headers = auth_headers(requester)

    null_title = await client.patch(
        f"/api/v1/tickets/{ticket['id']}", headers=headers, json={"title": None}
    )
    assert null_title.status_code == 422

    assign = await client.patch(
        f"/api/v1/tickets/{ticket['id']}", headers=headers, json={"assignee_id": agent.id}
    )
    assert assign.status_code == 403
    assert assign.json()["error"]["code"] == "assignee_change_forbidden"

    illegal_status = await client.patch(
        f"/api/v1/tickets/{ticket['id']}", headers=headers, json={"status": "in_progress"}
    )
    assert illegal_status.status_code == 403

    invalid_assignee = await client.patch(
        f"/api/v1/tickets/{ticket['id']}",
        headers=auth_headers(agent),
        json={"assignee_id": requester.id},
    )
    assert invalid_assignee.status_code == 422
    assert invalid_assignee.json()["error"]["code"] == "invalid_assignee_role"

    cancelled = await client.patch(
        f"/api/v1/tickets/{ticket['id']}", headers=headers, json={"status": "cancelled"}
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    locked = await client.patch(
        f"/api/v1/tickets/{ticket['id']}", headers=headers, json={"title": "改名后的标题"}
    )
    assert locked.status_code == 422
    assert locked.json()["error"]["code"] == "ticket_content_locked"


async def test_internal_comments_are_hidden_from_requesters(
    client: AsyncClient,
    requester: User,
    agent: User,
    auth_headers: AuthHeaders,
) -> None:
    ticket = await create_ticket(client, auth_headers(requester))
    base_url = f"/api/v1/tickets/{ticket['id']}/comments"

    public = await client.post(
        base_url, headers=auth_headers(agent), json={"body": "已收到，正在排查。"}
    )
    assert public.status_code == 201
    assert public.json()["is_internal"] is False

    internal = await client.post(
        base_url,
        headers=auth_headers(agent),
        json={"body": "内部：疑似交换机端口故障。", "is_internal": True},
    )
    assert internal.status_code == 201
    assert internal.json()["is_internal"] is True

    requester_view = await client.get(base_url, headers=auth_headers(requester))
    assert requester_view.json()["total"] == 1
    assert requester_view.json()["items"][0]["body"] == "已收到，正在排查。"

    # 普通用户伪造 is_internal 会被降级为公开评论
    forged = await client.post(
        base_url,
        headers=auth_headers(requester),
        json={"body": "这条其实应该是公开的", "is_internal": True},
    )
    assert forged.status_code == 201
    assert forged.json()["is_internal"] is False

    staff_view = await client.get(base_url, headers=auth_headers(agent))
    assert staff_view.json()["total"] == 3


async def test_optimistic_lock_rejects_stale_version(
    client: AsyncClient,
    requester: User,
    auth_headers: AuthHeaders,
) -> None:
    ticket = await create_ticket(client, auth_headers(requester))
    headers = auth_headers(requester)

    first = await client.patch(
        f"/api/v1/tickets/{ticket['id']}",
        headers=headers,
        json={"title": "第一次修改标题", "version": 1},
    )
    assert first.status_code == 200
    assert first.json()["version"] == 2

    stale = await client.patch(
        f"/api/v1/tickets/{ticket['id']}",
        headers=headers,
        json={"description": "基于旧版本提交的修改内容。", "version": 1},
    )
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "stale_ticket_version"
    assert stale.json()["error"]["details"]["current_version"] == 2


async def test_list_pagination_and_search(
    client: AsyncClient,
    requester: User,
    auth_headers: AuthHeaders,
) -> None:
    headers = auth_headers(requester)
    for index in range(3):
        await create_ticket(client, headers, title=f"分页测试工单 {index}")

    first_page = await client.get(
        "/api/v1/tickets",
        headers=headers,
        params={"page": 1, "page_size": 2, "status": "open", "sort_order": "asc"},
    )
    body = first_page.json()
    assert body["total"] == 3
    assert body["pages"] == 2
    assert body["has_next"] is True
    assert len(body["items"]) == 2

    second_page = await client.get(
        "/api/v1/tickets",
        headers=headers,
        params={"page": 2, "page_size": 2, "status": "open", "sort_order": "asc"},
    )
    assert len(second_page.json()["items"]) == 1
    assert second_page.json()["has_next"] is False

    search = await client.get("/api/v1/tickets", headers=headers, params={"q": "分页测试工单 1"})
    assert search.json()["total"] == 1


async def test_closed_ticket_is_read_only(
    client: AsyncClient,
    requester: User,
    agent: User,
    auth_headers: AuthHeaders,
) -> None:
    ticket = await create_ticket(client, auth_headers(requester))
    headers = auth_headers(agent)
    for target, version in (("in_progress", 1), ("resolved", 2), ("closed", 3)):
        response = await client.patch(
            f"/api/v1/tickets/{ticket['id']}",
            headers=headers,
            json={"status": target, "version": version},
        )
        assert response.status_code == 200, response.text

    comment = await client.post(
        f"/api/v1/tickets/{ticket['id']}/comments",
        headers=auth_headers(requester),
        json={"body": "关闭后还能评论吗？"},
    )
    assert comment.status_code == 422
    assert comment.json()["error"]["code"] == "ticket_closed"
