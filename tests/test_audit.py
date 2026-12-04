from httpx import AsyncClient

from app.models.user import User
from tests.conftest import AuthHeaders


async def test_audit_log_records_writes_and_filters(
    client: AsyncClient,
    admin: User,
    requester: User,
    auth_headers: AuthHeaders,
) -> None:
    created = await client.post(
        "/api/v1/tickets",
        headers=auth_headers(requester),
        json={
            "title": "审计测试工单",
            "description": "用于验证创建工单会写入审计日志。",
            "priority": "high",
        },
    )
    ticket_id = created.json()["id"]

    forbidden = await client.get("/api/v1/audit-logs", headers=auth_headers(requester))
    assert forbidden.status_code == 403

    response = await client.get(
        "/api/v1/audit-logs",
        headers=auth_headers(admin),
        params={"action": "ticket.created", "entity_type": "ticket"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    entry = body["items"][0]
    assert entry["entity_id"] == str(ticket_id)
    assert entry["actor_id"] == requester.id
    assert entry["details"]["priority"] == "high"
    assert entry["request_id"]
