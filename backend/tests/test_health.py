"""Tests for liveness, readiness, and database connectivity probes."""

from unittest.mock import AsyncMock, patch

from httpx import AsyncClient


async def test_health_liveness_returns_ok(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "creatormitra-api"
    assert "X-Request-ID" in response.headers


async def test_health_readiness_returns_ready_when_dependencies_ok(client: AsyncClient) -> None:
    with (
        patch("app.api.v1.health.check_database_health", new=AsyncMock(return_value=True)),
        patch("app.api.v1.health.check_redis_health", new=AsyncMock(return_value=True)),
    ):
        response = await client.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"database": "ok", "redis": "ok"},
    }


async def test_health_readiness_returns_503_when_dependency_unavailable(
    client: AsyncClient,
) -> None:
    with (
        patch("app.api.v1.health.check_database_health", new=AsyncMock(return_value=True)),
        patch(
            "app.api.v1.health.check_redis_health",
            new=AsyncMock(side_effect=ConnectionError("redis down")),
        ),
    ):
        response = await client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "degraded",
        "checks": {"database": "ok", "redis": "unavailable"},
    }
