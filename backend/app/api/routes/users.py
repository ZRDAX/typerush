import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from backend.app.api.routes.leaderboard import fetch_leaderboard
from backend.app.api.schemas import (
    PlayerStatsRead,
    ProfileCreate,
    ProfilePatch,
    RecentTraining,
    SoloTrainingSessionCreate,
    SoloTrainingSessionRead,
    UserProfile,
    UserSettings,
    UserSettingsPatch,
)
from backend.app.core.auth import CurrentUser, get_current_user
from backend.app.core.config import Settings, get_settings
from backend.app.core.supabase_rest import SupabaseRest
from backend.app.domain.stats import PlayerStats

# Quantos treinos aparecem na lista "Últimos treinos" do perfil.
RECENT_TRAININGS = 6

router = APIRouter(prefix="/users/me", tags=["users"])
_PROFILE_FIELDS = "id,username,email,display_name,avatar_url,created_at,updated_at"
_SOLO_SESSION_FIELDS = (
    "id,user_id,text_id,text_title,language,difficulty,net_wpm,raw_wpm,accuracy,"
    "elapsed_seconds,errors,corrected_errors,characters_typed,created_at"
)
UserDep = Annotated[CurrentUser, Depends(get_current_user)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def _rest(settings: Settings, user: CurrentUser) -> SupabaseRest:
    return SupabaseRest(settings, user)


async def _profile(rest: SupabaseRest, user: CurrentUser) -> UserProfile:
    rows = await rest.request(
        "GET",
        "users",
        params={"id": f"eq.{user.id}", "select": _PROFILE_FIELDS, "limit": "1"},
    )
    if not rows:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found.")
    return UserProfile.model_validate(rows[0])


@router.get("", response_model=UserProfile)
async def get_profile(
    user: UserDep,
    settings: SettingsDep,
) -> UserProfile:
    return await _profile(_rest(settings, user), user)


@router.post("", response_model=UserProfile, status_code=status.HTTP_201_CREATED)
async def create_profile(
    request: ProfileCreate,
    user: UserDep,
    settings: SettingsDep,
) -> UserProfile:
    if not user.email:
        raise HTTPException(
            status_code=400,
            detail="An email address is required to create a profile.",
        )

    rest = _rest(settings, user)
    try:
        rows = await rest.request(
            "POST",
            "users",
            params={"select": _PROFILE_FIELDS},
            payload={
                "id": str(user.id),
                "username": request.username,
                "email": user.email,
                "display_name": request.display_name or request.username,
            },
        )
    except HTTPException as exc:
        if exc.status_code != status.HTTP_409_CONFLICT:
            raise
        # A retry after a lost response is idempotent. A different unique-key
        # collision remains a conflict and is not returned to the caller.
        try:
            return await _profile(rest, user)
        except HTTPException as profile_error:
            if profile_error.status_code != status.HTTP_404_NOT_FOUND:
                raise
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Username or email is already in use.",
            ) from exc
    if not rows:
        return await _profile(rest, user)
    return UserProfile.model_validate(rows[0])


@router.patch("", response_model=UserProfile)
async def update_profile(
    request: ProfilePatch,
    user: UserDep,
    settings: SettingsDep,
) -> UserProfile:
    changes = request.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=400, detail="At least one profile field must be provided.")
    rest = _rest(settings, user)
    rows = await rest.request(
        "PATCH",
        "users",
        params={"id": f"eq.{user.id}", "select": _PROFILE_FIELDS},
        payload=changes,
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return UserProfile.model_validate(rows[0])


@router.get("/settings", response_model=UserSettings)
async def get_settings_for_user(
    user: UserDep,
    settings: SettingsDep,
) -> UserSettings:
    rest = _rest(settings, user)
    rows = await rest.request(
        "GET",
        "user_settings",
        params={"user_id": f"eq.{user.id}", "select": "*", "limit": "1"},
    )
    if not rows:
        raise HTTPException(status_code=404, detail="User settings not found.")
    return UserSettings.model_validate(rows[0])


@router.patch("/settings", response_model=UserSettings)
async def update_settings_for_user(
    request: UserSettingsPatch,
    user: UserDep,
    settings: SettingsDep,
) -> UserSettings:
    changes = request.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=400, detail="At least one settings field must be provided.")
    rest = _rest(settings, user)
    rows = await rest.request(
        "PATCH",
        "user_settings",
        params={"user_id": f"eq.{user.id}", "select": "*"},
        payload=changes,
    )
    if not rows:
        raise HTTPException(status_code=404, detail="User settings not found.")
    return UserSettings.model_validate(rows[0])


@router.post(
    "/solo-sessions",
    response_model=SoloTrainingSessionRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_solo_session(
    request: SoloTrainingSessionCreate,
    user: UserDep,
    settings: SettingsDep,
) -> SoloTrainingSessionRead:
    payload = request.model_dump(mode="json")
    payload["user_id"] = str(user.id)
    rows = await _rest(settings, user).request(
        "POST",
        "solo_sessions",
        params={"select": _SOLO_SESSION_FIELDS, "on_conflict": "id"},
        payload=payload,
        prefer="resolution=ignore-duplicates,return=representation",
    )
    if not rows:
        # A repeated request with the same client-generated ID is idempotent.
        rows = await _rest(settings, user).request(
            "GET",
            "solo_sessions",
            params={
                "id": f"eq.{request.id}",
                "user_id": f"eq.{user.id}",
                "select": _SOLO_SESSION_FIELDS,
                "limit": "1",
            },
        )
    if not rows:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Supabase did not return the saved training session.",
        )
    return SoloTrainingSessionRead.model_validate(rows[0])


@router.get("/solo-sessions", response_model=list[SoloTrainingSessionRead])
async def list_solo_sessions(
    user: UserDep,
    settings: SettingsDep,
) -> list[SoloTrainingSessionRead]:
    rows = await _rest(settings, user).request(
        "GET",
        "solo_sessions",
        params={
            "user_id": f"eq.{user.id}",
            "select": _SOLO_SESSION_FIELDS,
            "order": "created_at.desc",
            "limit": "50",
        },
    )
    return [SoloTrainingSessionRead.model_validate(row) for row in rows]


@router.get("/stats", response_model=PlayerStatsRead)
async def get_player_stats(user: UserDep, settings: SettingsDep) -> PlayerStatsRead:
    """Resumo do perfil: médias, recordes, evolução recente e posição no ranking."""
    rest = _rest(settings, user)
    # As duas consultas são independentes: em paralelo, o perfil abre na metade do tempo.
    rows, ranking = await asyncio.gather(
        rest.request(
            "GET",
            "solo_sessions",
            params={
                "user_id": f"eq.{user.id}",
                "select": "net_wpm,accuracy,elapsed_seconds,difficulty,created_at",
                "order": "created_at.desc",
                "limit": "1000",
            },
        ),
        fetch_leaderboard(rest, limit=1),
    )
    stats = PlayerStats.from_sessions(rows or [])
    own = next((entry for entry in ranking if entry.is_self), None)
    return PlayerStatsRead(
        sessions=stats.sessions,
        best_wpm=stats.best_wpm,
        avg_wpm=stats.avg_wpm,
        avg_accuracy=stats.avg_accuracy,
        total_seconds=stats.total_seconds,
        recent_wpm=list(stats.recent_wpm),
        best_by_difficulty=stats.best_by_difficulty,
        global_rank=own.rank if own else None,
        # Os mais recentes primeiro, como o histórico de partidas do mockup.
        recent_trainings=[
            RecentTraining(
                created_at=row["created_at"],
                difficulty=row["difficulty"],
                net_wpm=row["net_wpm"],
                accuracy=row["accuracy"],
            )
            for row in (rows or [])[:RECENT_TRAININGS]
        ],
    )
