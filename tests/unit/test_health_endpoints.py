"""Unit tests for FastAPI health endpoints (/health/live and /health/ready)."""

from unittest.mock import AsyncMock, patch
import pytest
from httpx import ASGITransport, AsyncClient

from nudisetu.main import app


@pytest.mark.asyncio
async def test_health_live_endpoint_succeeds_without_database():
    """Verify /health/live returns 200 OK without requiring database connectivity."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
        response = await client.get("/health/live")
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "alive"
        assert payload["service"] == "nudisetu"
        assert payload["version"] == "0.1.0"


@pytest.mark.asyncio
async def test_health_ready_endpoint_failure_when_database_unavailable():
    """Verify /health/ready returns 503 Service Unavailable when database is unreachable."""
    with patch("nudisetu.main.check_database_health", new_callable=AsyncMock) as mock_health:
        mock_health.return_value = False
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
            response = await client.get("/health/ready")
            assert response.status_code == 503
            payload = response.json()
            assert payload["status"] == "degraded"
            assert payload["database"] == "disconnected"


@pytest.mark.asyncio
async def test_health_ready_endpoint_success_when_database_available():
    """Verify /health/ready returns 200 OK when database health check succeeds."""
    with patch("nudisetu.main.check_database_health", new_callable=AsyncMock) as mock_health:
        mock_health.return_value = True
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
            response = await client.get("/health/ready")
            assert response.status_code == 200
            payload = response.json()
            assert payload["status"] == "ready"
            assert payload["database"] == "connected"


@pytest.mark.asyncio
async def test_health_endpoints_do_not_leak_credentials():
    """Verify that health endpoints never leak connection strings or passwords."""
    sensitive_fragments = [
        "password",
        "nudisetu_password",
        "postgresql+asyncpg://",
        "secret",
    ]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8000") as client:
        live_res = await client.get("/health/live")
        live_text = live_res.text.lower()
        for fragment in sensitive_fragments:
            assert fragment not in live_text

        with patch("nudisetu.main.check_database_health", new_callable=AsyncMock) as mock_health:
            mock_health.return_value = False
            ready_res = await client.get("/health/ready")
            ready_text = ready_res.text.lower()
            for fragment in sensitive_fragments:
                assert fragment not in ready_text
