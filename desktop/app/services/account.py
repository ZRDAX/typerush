from __future__ import annotations

from typing import Any

from desktop.app.services.api_client import ApiClient


class AccountApi(ApiClient):
    """Player preferences and solo training history."""

    generic_error = "Não foi possível concluir a operação da conta."

    async def get_settings(self, access_token: str) -> dict[str, Any]:
        return await self._send("GET", "/api/v1/users/me/settings", access_token)

    async def update_settings(self, access_token: str, changes: dict[str, Any]) -> dict[str, Any]:
        return await self._send("PATCH", "/api/v1/users/me/settings", access_token, payload=changes)

    async def save_solo_session(self, access_token: str, result: dict[str, Any]) -> dict[str, Any]:
        return await self._send(
            "POST", "/api/v1/users/me/solo-sessions", access_token, payload=result
        )

    async def get_solo_sessions(self, access_token: str) -> list[dict[str, Any]]:
        return await self._send("GET", "/api/v1/users/me/solo-sessions", access_token)
