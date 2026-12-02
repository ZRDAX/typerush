from __future__ import annotations

from typing import Any

import httpx


class AccountApi:
    def __init__(self, api_url: str) -> None:
        self.api_url = api_url.rstrip("/")

    async def get_settings(self, access_token: str) -> dict[str, Any]:
        return await self._request("GET", "/api/v1/users/me/settings", access_token)

    async def update_settings(
        self, access_token: str, changes: dict[str, Any]
    ) -> dict[str, Any]:
        return await self._request(
            "PATCH", "/api/v1/users/me/settings", access_token, payload=changes
        )

    async def save_solo_session(
        self, access_token: str, result: dict[str, Any]
    ) -> dict[str, Any]:
        return await self._request(
            "POST", "/api/v1/users/me/solo-sessions", access_token, payload=result
        )

    async def get_solo_sessions(self, access_token: str) -> list[dict[str, Any]]:
        return await self._request("GET", "/api/v1/users/me/solo-sessions", access_token)

    async def _request(
        self,
        method: str,
        path: str,
        access_token: str,
        *,
        payload: dict[str, Any] | None = None,
    ) -> Any:
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                response = await client.request(
                    method,
                    f"{self.api_url}{path}",
                    headers={"Authorization": f"Bearer {access_token}"},
                    json=payload,
                )
        except httpx.RequestError as exc:
            raise RuntimeError("Não foi possível conectar à API TypeRush.") from exc
        if response.is_error:
            raise RuntimeError("Não foi possível concluir a operação da conta.")
        return response.json()
