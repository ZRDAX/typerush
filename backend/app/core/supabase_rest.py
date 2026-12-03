import re
from typing import Any

import httpx
from fastapi import HTTPException, status

from backend.app.core.auth import CurrentUser
from backend.app.core.config import Settings


class SupabaseRest:
    """User-scoped PostgREST client. Requests carry the user's JWT so RLS applies."""

    def __init__(self, settings: Settings, user: CurrentUser) -> None:
        if not settings.supabase_url or not settings.supabase_anon_key:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Supabase data access is not configured.",
            )
        self._base_url = f"{settings.supabase_url.rstrip('/')}/rest/v1"
        self._headers = {
            "apikey": settings.supabase_anon_key,
            "Authorization": f"Bearer {user.access_token}",
        }

    async def request(
        self,
        method: str,
        table: str,
        *,
        params: dict[str, str] | None = None,
        payload: dict[str, Any] | None = None,
        prefer: str = "return=representation",
    ) -> Any:
        headers = dict(self._headers)
        headers["Prefer"] = prefer
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.request(
                    method,
                    f"{self._base_url}/{table}",
                    params=params,
                    json=payload,
                    headers=headers,
                )
        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Supabase data service is temporarily unavailable.",
            ) from exc

        if response.status_code in {status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN}:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="The Supabase session is no longer valid.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if response.status_code == status.HTTP_409_CONFLICT:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Profile already exists.",
            )
        if response.status_code >= 500:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Supabase data service returned an error.",
            )
        if response.is_error:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Supabase rejected the requested data.",
            )
        if not response.content:
            return None
        return response.json()

    async def rpc(self, function: str, *, payload: dict[str, Any]) -> Any:
        if not re.fullmatch(r"[a-z][a-z0-9_]*", function):
            raise ValueError("Invalid RPC function name.")
        headers = dict(self._headers)
        headers["Content-Profile"] = "app_private"
        headers["Prefer"] = "return=representation"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    f"{self._base_url}/rpc/{function}",
                    json=payload,
                    headers=headers,
                )
        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Supabase data service is temporarily unavailable.",
            ) from exc

        if response.is_error:
            try:
                error = response.json()
            except ValueError:
                error = {}
            code = error.get("code") if isinstance(error, dict) else None
            message = error.get("message") if isinstance(error, dict) else None
            mapped_status = {
                "28000": status.HTTP_401_UNAUTHORIZED,
                "42501": status.HTTP_403_FORBIDDEN,
                "P0002": status.HTTP_404_NOT_FOUND,
                "P0001": status.HTTP_409_CONFLICT,
                "23505": status.HTTP_409_CONFLICT,
                "22023": status.HTTP_422_UNPROCESSABLE_ENTITY,
            }.get(code, status.HTTP_502_BAD_GATEWAY)
            safe_messages = {
                "authentication_required",
                "room_not_found",
                "room_not_waiting",
                "private_room_requires_code",
                "room_full",
                "room_membership_not_found",
                "room_or_membership_not_found",
                "host_required",
                "room_requires_two_players",
                "players_not_ready",
                "invalid_room_name",
                "invalid_max_players",
                "invalid_difficulty",
                "invalid_text_mode",
                "max_players_below_members",
                "provide_room_id_or_code",
                "invalid_preferred_players",
                "invalid_language",
                "season_not_active",
                "already_in_active_room",
                "already_in_matchmaking_queue",
            }
            detail = (
                message
                if message in safe_messages
                else "Supabase rejected the requested operation."
            )
            raise HTTPException(status_code=mapped_status, detail=detail)
        return response.json() if response.content else None


class SupabasePublicRest:
    """Read-only PostgREST client for rows explicitly exposed to the anon role."""

    def __init__(self, settings: Settings) -> None:
        if not settings.supabase_url or not settings.supabase_anon_key:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Supabase data access is not configured.",
            )
        self._base_url = f"{settings.supabase_url.rstrip('/')}/rest/v1"
        self._headers = {
            "apikey": settings.supabase_anon_key,
            "Authorization": f"Bearer {settings.supabase_anon_key}",
        }

    async def get(self, table: str, *, params: dict[str, str]) -> Any:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    f"{self._base_url}/{table}",
                    params=params,
                    headers=self._headers,
                )
        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Supabase data service is temporarily unavailable.",
            ) from exc

        if response.status_code in {status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN}:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Supabase rejected the public data request.",
            )
        if response.status_code >= 500:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Supabase data service returned an error.",
            )
        if response.is_error:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Supabase rejected the public data request.",
            )
        return response.json() if response.content else []
