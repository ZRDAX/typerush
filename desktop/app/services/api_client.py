from __future__ import annotations

from typing import Any

import httpx


class ApiError(RuntimeError):
    """Error shown to the player when a call to the TypeRush API fails."""


class ApiClient:
    """Base class for the desktop's HTTP clients of the TypeRush API.

    It owns what every client repeats: the base URL, the bearer token header,
    the timeout and the network error handling. Subclasses only describe their
    endpoints and override ``_error_message`` to explain failures in their own
    words (polymorphism).
    """

    timeout_seconds = 8.0
    generic_error = "A operação não foi concluída."

    def __init__(self, api_url: str) -> None:
        self._api_url = api_url.rstrip("/")

    @property
    def api_url(self) -> str:
        return self._api_url

    async def _send(
        self,
        method: str,
        path: str,
        access_token: str | None,
        *,
        params: dict[str, str] | None = None,
        payload: dict[str, Any] | None = None,
    ) -> Any:
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.request(
                    method,
                    f"{self._api_url}{path}",
                    headers=_auth_header(access_token),
                    params=params,
                    json=payload,
                )
        except httpx.RequestError as exc:
            raise ApiError("Não foi possível conectar à API TypeRush.") from exc
        if response.is_error:
            raise ApiError(self._error_message(_error_detail(response)))
        if response.status_code == 204 or not response.content:
            return None
        return response.json()

    def _error_message(self, detail: str | None) -> str:
        """Translate the API's error code into a message. Subclasses refine it."""
        return self.generic_error


def _auth_header(access_token: str | None) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"} if access_token else {}


def _error_detail(response: httpx.Response) -> str | None:
    try:
        detail = response.json().get("detail")
    except (ValueError, AttributeError):
        return None
    return detail if isinstance(detail, str) else None
