from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from backend.app.api.schemas import RoomCreate, RoomJoin, RoomLeaveResult, RoomRead, RoomReadyPatch
from backend.app.core.auth import CurrentUser, get_current_user
from backend.app.core.config import Settings, get_settings
from backend.app.core.supabase_rest import SupabaseRest

router = APIRouter(prefix="/rooms", tags=["rooms"])
UserDep = Annotated[CurrentUser, Depends(get_current_user)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
_ROOM_SELECT = (
    "id,name,code,host_user_id,status,is_private,max_players,difficulty,created_at,updated_at,"
    "room_members(user_id,status,is_ready,joined_at,last_seen_at)"
)


def _rest(settings: Settings, user: CurrentUser) -> SupabaseRest:
    return SupabaseRest(settings, user)


def _room_read(data: dict) -> RoomRead:
    normalized = dict(data)
    members = normalized.pop("room_members", normalized.get("members", []))
    normalized["members"] = members or []
    normalized["member_count"] = normalized.get("member_count", len(normalized["members"]))
    return RoomRead.model_validate(normalized)


async def _fetch_room(rest: SupabaseRest, room_id: UUID) -> RoomRead:
    rows = await rest.request(
        "GET",
        "rooms",
        params={"id": f"eq.{room_id}", "select": _ROOM_SELECT, "limit": "1"},
    )
    if not rows:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found.")
    return _room_read(rows[0])


@router.get("", response_model=list[RoomRead], summary="List public rooms waiting for players")
async def list_rooms(user: UserDep, settings: SettingsDep) -> list[RoomRead]:
    rows = await _rest(settings, user).request(
        "GET",
        "rooms",
        params={
            "is_private": "eq.false",
            "status": "eq.waiting",
            "select": _ROOM_SELECT,
            "order": "created_at.desc",
            "limit": "50",
        },
    )
    return [_room_read(row) for row in rows]


@router.post("", response_model=RoomRead, status_code=status.HTTP_201_CREATED)
async def create_room(request: RoomCreate, user: UserDep, settings: SettingsDep) -> RoomRead:
    result = await _rest(settings, user).rpc(
        "room_create",
        payload={
            "p_name": request.name,
            "p_is_private": request.is_private,
            "p_max_players": request.max_players,
            "p_difficulty": request.difficulty.value,
        },
    )
    return _room_read(result)


@router.post("/join", response_model=RoomRead)
async def join_room(request: RoomJoin, user: UserDep, settings: SettingsDep) -> RoomRead:
    result = await _rest(settings, user).rpc(
        "room_join",
        payload={
            "p_room_id": str(request.room_id) if request.room_id else None,
            "p_code": request.code,
        },
    )
    return _room_read(result)


@router.get("/{room_id}", response_model=RoomRead)
async def get_room(room_id: UUID, user: UserDep, settings: SettingsDep) -> RoomRead:
    return await _fetch_room(_rest(settings, user), room_id)


@router.post("/{room_id}/leave", response_model=RoomLeaveResult)
async def leave_room(room_id: UUID, user: UserDep, settings: SettingsDep) -> RoomLeaveResult:
    left = await _rest(settings, user).rpc("room_leave", payload={"p_room_id": str(room_id)})
    return RoomLeaveResult(left=bool(left))


@router.post("/{room_id}/ready", response_model=RoomRead)
async def set_room_ready(
    room_id: UUID,
    request: RoomReadyPatch,
    user: UserDep,
    settings: SettingsDep,
) -> RoomRead:
    result = await _rest(settings, user).rpc(
        "room_set_ready",
        payload={"p_room_id": str(room_id), "p_is_ready": request.is_ready},
    )
    return _room_read(result)


@router.post("/{room_id}/start", response_model=RoomRead)
async def start_room(room_id: UUID, user: UserDep, settings: SettingsDep) -> RoomRead:
    result = await _rest(settings, user).rpc("room_start", payload={"p_room_id": str(room_id)})
    return _room_read(result)


@router.delete("/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
async def close_room(room_id: UUID, user: UserDep, settings: SettingsDep) -> None:
    await _rest(settings, user).rpc("room_close", payload={"p_room_id": str(room_id)})
