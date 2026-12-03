from __future__ import annotations

import json
from typing import Any

from websockets.asyncio.client import ClientConnection, connect


class MultiplayerConnection:
    """Small authenticated WebSocket client used by the desktop race screen."""

    def __init__(self, websocket: ClientConnection) -> None:
        self._websocket = websocket
        self._sequence = 0
        self._user_id: str | None = None

    @classmethod
    async def open(cls, url: str, access_token: str) -> MultiplayerConnection:
        websocket = await connect(
            url,
            subprotocols=["typerush", f"bearer.{access_token}"],
            max_size=16_384,
            ping_interval=20,
            ping_timeout=20,
        )
        return cls(websocket)

    async def send_key(self, key: str) -> None:
        if len(key) != 1 or not key.isprintable():
            raise ValueError("Send one printable character at a time.")
        await self._send({"type": "key", "seq": self._sequence, "key": key})

    async def send_backspace(self) -> None:
        await self._send({"type": "backspace", "seq": self._sequence})

    async def receive(self) -> dict[str, Any]:
        """Próximo evento do servidor.

        O contador de teclas só é redefinido pelo ``snapshot``, que traz o estado
        completo (texto digitado + próximo número). Ecos de progresso e recusas não
        mexem nele: com atraso de rede, o eco de uma tecla antiga chega depois de
        outras já enviadas, e voltar o contador fazia o servidor descartar teclas
        como repetidas (a corrida parava em 77% com o texto todo digitado).
        """
        event = json.loads(await self._websocket.recv())
        if event.get("type") == "snapshot":
            self._sequence = int(event.get("next_sequence", 0))
            self._user_id = event.get("self_user_id")
        return event

    async def close(self) -> None:
        await self._websocket.close()

    async def _send(self, event: dict[str, Any]) -> None:
        await self._websocket.send(json.dumps(event, separators=(",", ":")))
        self._sequence += 1
