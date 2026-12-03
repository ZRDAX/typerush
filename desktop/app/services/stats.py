from __future__ import annotations

from typing import Any

from desktop.app.services.api_client import ApiClient


class StatsApi(ApiClient):
    """Ranking e estatísticas do jogador (herda rede e erros de ``ApiClient``)."""

    # O servidor gratuito pode estar acordando: a primeira resposta leva até 1 minuto.
    timeout_seconds = 60.0
    generic_error = "Não foi possível carregar o ranking agora."

    def __init__(self, access_token: str, api_url: str) -> None:
        super().__init__(api_url)
        self._access_token = access_token

    async def leaderboard(
        self, *, period: str = "all", difficulty: str | None = None
    ) -> list[dict[str, Any]]:
        params = {"period": period}
        if difficulty:
            params["difficulty"] = difficulty
        rows = await self._send("GET", "/api/v1/leaderboard", self._access_token, params=params)
        return list(rows or [])

    async def player_stats(self) -> dict[str, Any]:
        return await self._send("GET", "/api/v1/users/me/stats", self._access_token) or {}
