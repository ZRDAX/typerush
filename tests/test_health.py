import httpx
import pytest

from backend.app.main import app


@pytest.mark.asyncio
async def test_health_endpoint_reports_api_process() -> None:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "typerush-api"}


@pytest.mark.asyncio
async def test_openapi_document_is_available() -> None:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/openapi.json")

    assert response.status_code == 200
    assert "/api/v1/health" in response.json()["paths"]
    assert "/api/v1/rooms" in response.json()["paths"]
    assert "/api/v1/matchmaking/queue" in response.json()["paths"]
