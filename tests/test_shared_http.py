import httpx
import pytest

from backend.app.core import http as backend_http
from desktop.app.services import http as desktop_http


@pytest.mark.asyncio
async def test_backend_reuses_one_client_and_closes_it() -> None:
    first = backend_http.shared_client()

    assert backend_http.shared_client() is first  # mesma conexão para as próximas chamadas
    await backend_http.close_shared_client()
    assert first.is_closed
    assert backend_http.shared_client() is not first


@pytest.mark.asyncio
async def test_desktop_wake_up_pings_health(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        return httpx.Response(200, json={"status": "ok"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(desktop_http, "shared_client", lambda: client)

    assert await desktop_http.wake_up_server("https://api.example/") is True
    assert seen == ["/api/v1/health"]


@pytest.mark.asyncio
async def test_desktop_wake_up_ignores_an_offline_server(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline", request=request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(desktop_http, "shared_client", lambda: client)

    assert await desktop_http.wake_up_server("https://api.example") is False
