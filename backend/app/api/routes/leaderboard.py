from typing import Annotated

from fastapi import APIRouter, Depends

from backend.app.api.schemas import LeaderboardEntry, LeaderboardPeriod, TextDifficulty
from backend.app.core.auth import CurrentUser, get_current_user
from backend.app.core.config import Settings, get_settings
from backend.app.core.supabase_rest import SupabaseRest

router = APIRouter(prefix="/leaderboard", tags=["leaderboard"])
UserDep = Annotated[CurrentUser, Depends(get_current_user)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


async def fetch_leaderboard(
    rest: SupabaseRest,
    *,
    period: LeaderboardPeriod = LeaderboardPeriod.ALL,
    difficulty: TextDifficulty | None = None,
    limit: int = 50,
) -> list[LeaderboardEntry]:
    rows = await rest.rpc(
        "leaderboard",
        payload={
            "p_period": period.value,
            "p_difficulty": difficulty.value if difficulty else None,
            "p_limit": limit,
        },
    )
    return [LeaderboardEntry.model_validate(row) for row in rows or []]


@router.get("", response_model=list[LeaderboardEntry])
async def get_leaderboard(
    user: UserDep,
    settings: SettingsDep,
    period: LeaderboardPeriod = LeaderboardPeriod.ALL,
    difficulty: TextDifficulty | None = None,
) -> list[LeaderboardEntry]:
    """Top 50 pelo melhor WPM líquido; a linha de quem pede vem sempre junto."""
    return await fetch_leaderboard(
        SupabaseRest(settings, user), period=period, difficulty=difficulty
    )
