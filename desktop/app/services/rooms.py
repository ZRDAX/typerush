from __future__ import annotations

from typing import Any

from desktop.app.services.api_client import ApiClient


class RoomsApi(ApiClient):
    """Rooms and matchmaking. Keeps the player's token so screens don't repeat it."""

    generic_error = "A operação da sala não foi concluída."
    _messages = {
        "room_full": "A sala está cheia.",
        "room_not_found": "A sala não existe ou não está mais disponível.",
        "room_requires_two_players": "São necessários pelo menos dois jogadores.",
        "players_not_ready": "Todos os jogadores precisam estar prontos.",
        "private_room_requires_code": "Esta sala exige um código de convite.",
        "already_in_active_room": "Você já está em outra sala ativa.",
        "already_in_matchmaking_queue": "Você já está na fila de partidas.",
        "invalid_difficulty": "Escolha um nível de texto válido.",
    }

    def __init__(self, access_token: str, api_url: str) -> None:
        super().__init__(api_url)
        self._access_token = access_token

    async def request(
        self,
        method: str,
        path: str,
        *,
        payload: dict[str, Any] | None = None,
    ) -> Any:
        return await self._send(method, f"/api/v1{path}", self._access_token, payload=payload)

    def _error_message(self, detail: str | None) -> str:
        return self._messages.get(detail or "", self.generic_error)
