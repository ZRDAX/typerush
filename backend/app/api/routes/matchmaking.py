from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from backend.app.api.schemas import (
    MatchmakingCancelResult,
    MatchmakingEnqueue,
    MatchmakingQueueRead,
)
from backend.app.core.auth import CurrentUser, get_current_user
from backend.app.core.config import Settings, get_settings
from backend.app.core.supabase_rest import SupabaseRest

router = APIRouter(prefix="/matchmaking", tags=["matchmaking"])
UserDep = Annotated[CurrentUser, Depends(get_current_user)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


@router.post("/queue", response_model=MatchmakingQueueRead, status_code=status.HTTP_202_ACCEPTED)
async def enqueue_for_matchmaking(
    request: MatchmakingEnqueue,
    user: UserDep,
    settings: SettingsDep,
) -> MatchmakingQueueRead:
    result = await SupabaseRest(settings, user).rpc(
        "matchmaking_enqueue",
        payload={
            "p_season_id": str(request.season_id) if request.season_id else None,
            "p_preferred_players": request.preferred_players,
            "p_language": request.language,
        },
    )
    return MatchmakingQueueRead.model_validate(result)


@router.get("/queue/me", response_model=MatchmakingQueueRead)
async def get_queue_status(user: UserDep, settings: SettingsDep) -> MatchmakingQueueRead:
    rows = await SupabaseRest(settings, user).request(
        "GET",
        "matchmaking_queue",
        params={
            "user_id": f"eq.{user.id}",
            "select": "*",
            "order": "queued_at.desc",
            "limit": "1",
        },
    )
    if not rows:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No matchmaking entry found.",
        )
    return MatchmakingQueueRead.model_validate(rows[0])


@router.delete("/queue", response_model=MatchmakingCancelResult)
async def cancel_matchmaking(user: UserDep, settings: SettingsDep) -> MatchmakingCancelResult:
    cancelled = await SupabaseRest(settings, user).rpc("matchmaking_cancel", payload={})
    return MatchmakingCancelResult(cancelled=bool(cancelled))
