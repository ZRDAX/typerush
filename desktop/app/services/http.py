"""Cliente HTTP compartilhado do aplicativo e o "despertador" do servidor.

Abrir um ``httpx.AsyncClient`` por chamada refaz a conexão TLS toda vez. Com um
cliente só, as conexões ficam abertas (keep-alive) e cada tela carrega mais rápido.
"""

from __future__ import annotations

import asyncio

import httpx

_LIMITS = httpx.Limits(max_keepalive_connections=10, keepalive_expiry=60)
# O plano gratuito do servidor dorme quando fica parado; acordar leva até 1 minuto.
WAKE_UP_SECONDS = 90.0
_client: httpx.AsyncClient | None = None
_loop: asyncio.AbstractEventLoop | None = None


def shared_client() -> httpx.AsyncClient:
    """Cliente do laço de eventos atual (recriado se o laço mudou, como nos testes)."""
    global _client, _loop
    loop = asyncio.get_running_loop()
    if _client is None or _client.is_closed or _loop is not loop:
        _client = httpx.AsyncClient(timeout=10.0, limits=_LIMITS)
        _loop = loop
    return _client


async def wake_up_server(api_url: str) -> bool:
    """Chama ``/health`` para o servidor acordar enquanto o jogador digita a senha."""
    try:
        response = await shared_client().get(
            f"{api_url.rstrip('/')}/api/v1/health", timeout=WAKE_UP_SECONDS
        )
    except httpx.HTTPError:
        return False
    return response.is_success
