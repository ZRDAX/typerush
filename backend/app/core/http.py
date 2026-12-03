"""Um só cliente HTTP para o Supabase, reaproveitado entre as requisições.

Abrir um ``httpx.AsyncClient`` por chamada refaz a conexão TLS toda vez
(~150 ms cada). Com o cliente compartilhado as conexões ficam abertas
(keep-alive) e as próximas chamadas saem direto.
"""

import asyncio

import httpx

_TIMEOUT = httpx.Timeout(10.0)
_LIMITS = httpx.Limits(max_connections=50, max_keepalive_connections=20, keepalive_expiry=60)
_client: httpx.AsyncClient | None = None
_loop: asyncio.AbstractEventLoop | None = None


def shared_client() -> httpx.AsyncClient:
    """Cliente do laço de eventos atual (recriado se o laço mudou, como nos testes)."""
    global _client, _loop
    loop = asyncio.get_running_loop()
    if _client is None or _client.is_closed or _loop is not loop:
        _client = httpx.AsyncClient(timeout=_TIMEOUT, limits=_LIMITS)
        _loop = loop
    return _client


async def close_shared_client() -> None:
    global _client
    if _client is not None:
        client, _client = _client, None
        await client.aclose()
