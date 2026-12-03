from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import flet as ft
import pytest

from backend.app.api.routes.leaderboard import get_leaderboard
from backend.app.api.routes.users import get_player_stats
from backend.app.api.schemas import LeaderboardPeriod, TextDifficulty
from backend.app.core.auth import CurrentUser
from backend.app.core.config import Settings
from backend.app.domain.stats import PlayerStats
from desktop.app.profile import ProfileScreen
from desktop.app.ranking import RankingScreen
from desktop.app.screen import FramedScreen, Navigation, Screen

SETTINGS = Settings(supabase_url="http://supabase", supabase_anon_key="anon")
PROFILE = {"username": "ana", "display_name": "Ana Lima", "created_at": "2026-10-15T12:00:00Z"}
_AT = {"created_at": "2026-12-01T10:00:00Z"}
SESSIONS = [  # do mais recente para o mais antigo, como a API devolve
    {"net_wpm": 60, "accuracy": 98, "elapsed_seconds": 30, "difficulty": "medium", **_AT},
    {"net_wpm": 72, "accuracy": 96, "elapsed_seconds": 40, "difficulty": "hard", **_AT},
    {"net_wpm": 48, "accuracy": 100, "elapsed_seconds": 50, "difficulty": "medium", **_AT},
]


def _entry(rank: int, username: str, *, is_self: bool = False) -> dict:
    return {
        "rank": rank,
        "username": username,
        "display_name": username.title(),
        "best_wpm": 150 - rank,
        "avg_wpm": 120 - rank,
        "avg_accuracy": 97.5,
        "sessions": 10,
        "is_self": is_self,
    }


def _texts(control: ft.Control) -> list[str]:
    found: list[str] = []

    def walk(node: object) -> None:
        if isinstance(node, ft.Text) and isinstance(node.value, str):
            found.append(node.value)
        for name in ("content", "controls"):
            child = getattr(node, name, None)
            if isinstance(child, list):
                for item in child:
                    walk(item)
            elif child is not None and not isinstance(child, str):
                walk(child)

    walk(control)
    return found


def test_player_stats_are_calculated_from_the_sessions() -> None:
    stats = PlayerStats.from_sessions(SESSIONS)

    assert stats.sessions == 3
    assert stats.best_wpm == 72
    assert stats.avg_wpm == 60
    assert stats.avg_accuracy == 98
    assert stats.total_seconds == 120
    assert stats.recent_wpm == (48, 72, 60)  # do mais antigo para o mais recente
    assert stats.best_by_difficulty == {"medium": 60, "hard": 72}
    assert PlayerStats.from_sessions([]) == PlayerStats()


@pytest.mark.asyncio
async def test_leaderboard_route_calls_the_database_function(monkeypatch) -> None:
    rpc = AsyncMock(return_value=[_entry(1, "ana", is_self=True)])
    monkeypatch.setattr("backend.app.api.routes.leaderboard.SupabaseRest.rpc", rpc)
    user = CurrentUser(id=uuid4(), email=None, access_token="token")

    entries = await get_leaderboard(
        user, SETTINGS, period=LeaderboardPeriod.WEEK, difficulty=TextDifficulty.HARD
    )

    assert entries[0].username == "ana" and entries[0].is_self
    rpc.assert_awaited_once_with(
        "leaderboard", payload={"p_period": "week", "p_difficulty": "hard", "p_limit": 50}
    )


@pytest.mark.asyncio
async def test_stats_route_adds_the_global_rank(monkeypatch) -> None:
    monkeypatch.setattr(
        "backend.app.api.routes.users.SupabaseRest.request", AsyncMock(return_value=SESSIONS)
    )
    monkeypatch.setattr(
        "backend.app.api.routes.leaderboard.SupabaseRest.rpc",
        AsyncMock(return_value=[_entry(1, "rei"), _entry(7, "ana", is_self=True)]),
    )
    user = CurrentUser(id=uuid4(), email=None, access_token="token")

    stats = await get_player_stats(user, SETTINGS)

    assert stats.sessions == 3 and stats.best_wpm == 72
    assert stats.global_rank == 7
    assert [item.net_wpm for item in stats.recent_trainings] == [60, 72, 48]


def test_framed_screens_share_the_frame_and_cannot_be_used_directly() -> None:
    assert issubclass(RankingScreen, FramedScreen) and issubclass(FramedScreen, Screen)
    with pytest.raises(TypeError):
        FramedScreen(PROFILE, Navigation())  # type: ignore[abstract]


def test_ranking_shows_podium_table_and_pins_the_player_outside_the_top() -> None:
    entries = [_entry(rank, f"jogador{rank}") for rank in range(1, 6)]
    entries.append(_entry(312, "ana", is_self=True))
    screen = RankingScreen(PROFILE, Navigation(), entries=entries)
    page, host = Mock(), ft.Container()

    texts = _texts(screen.show(page, host))

    assert page.title == "TypeRush · Ranking"
    assert {"Jogador1", "Jogador4", "312", "VOCÊ"} <= set(texts)


def test_ranking_loading_error_and_empty_states() -> None:
    loading = RankingScreen(PROFILE, Navigation(), entries=None)
    assert loading.is_loading
    assert "Carregando o ranking…" in _texts(loading.build())

    failed = RankingScreen(PROFILE, Navigation(), entries=None, error="Sem conexão.")
    assert not failed.is_loading
    assert "Sem conexão." in _texts(failed.build())

    empty = RankingScreen(PROFILE, Navigation(), entries=[])
    assert any("Ninguém treinou" in text for text in _texts(empty.build()))


def test_profile_shows_identity_numbers_and_records() -> None:
    stats = PlayerStats.from_sessions(SESSIONS)
    payload = {
        "sessions": stats.sessions,
        "best_wpm": stats.best_wpm,
        "avg_wpm": stats.avg_wpm,
        "avg_accuracy": stats.avg_accuracy,
        "total_seconds": stats.total_seconds,
        "recent_wpm": list(stats.recent_wpm),
        "best_by_difficulty": stats.best_by_difficulty,
        "global_rank": 7,
    }
    screen = ProfileScreen(PROFILE, Navigation(), stats=payload)
    page, host = Mock(), ft.Container()

    texts = _texts(screen.show(page, host))

    assert page.title == "TypeRush · Perfil"
    assert screen.heading == "Ana Lima"
    assert {"#7", "72", "98.0%", "3", "60 WPM", "72 WPM"} <= set(texts)
    assert any("desde out de 2026" in text for text in texts)
