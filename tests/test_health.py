from httpx import AsyncClient


async def test_liveness_and_readiness(client: AsyncClient) -> None:
    live = await client.get("/health/live")
    assert live.status_code == 200
    assert live.json() == {"status": "ok", "version": "1.0.0", "environment": "test"}

    ready = await client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json()["status"] == "ok"


async def test_root_and_not_found_use_stable_contract(client: AsyncClient) -> None:
    root = await client.get("/")
    assert root.status_code == 200
    assert root.json()["name"] == "FlowDesk"
    assert root.json()["docs"] == "/docs"

    missing = await client.get("/does-not-exist", headers={"X-Request-ID": "trace-0001"})
    assert missing.status_code == 404
    assert missing.headers["X-Request-ID"] == "trace-0001"
    error = missing.json()["error"]
    assert error["code"] == "not_found"
    assert error["request_id"] == "trace-0001"


async def test_invalid_request_id_is_replaced(client: AsyncClient) -> None:
    response = await client.get("/health/live", headers={"X-Request-ID": "bad"})
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] != "bad"
    assert len(response.headers["X-Request-ID"]) == 32


async def test_security_headers_are_present(client: AsyncClient) -> None:
    response = await client.get("/health/live")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Content-Security-Policy"].startswith("default-src 'none'")


async def test_cors_allows_local_frontend(client: AsyncClient) -> None:
    response = await client.get(
        "/health/live",
        headers={"Origin": "http://127.0.0.1:5173"},
    )
    assert response.headers["Access-Control-Allow-Origin"] == "http://127.0.0.1:5173"

    preflight = await client.options(
        "/api/v1/tickets",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers["Access-Control-Allow-Origin"] == "http://127.0.0.1:5173"
