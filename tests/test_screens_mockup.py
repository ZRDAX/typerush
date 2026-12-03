from unittest.mock import AsyncMock, Mock

import flet as ft
import pytest

from desktop.app.auth import password_strength
from desktop.app.profile import ProfileScreen
from desktop.app.ranking import RankingScreen
from desktop.app.screen import FramedScreen, Navigation
from desktop.app.settings import SettingsScreen
from tests.test_ranking_profile import PROFILE, _entry, _texts


def test_password_strength_matches_the_register_meter() -> None:
    assert password_strength("") == (0, "", "")
    assert password_strength("abc")[0] == 0  # curta demais
    assert password_strength("abcdefgh")[:2] == (1, "Fraca")
    assert password_strength("Abcdefgh1")[:2] == (3, "Boa")
    score, name, details = password_strength("lanes&Lights7")
    assert (score, name) == (4, "Forte")
    assert details == "13 caracteres, maiúsculas e minúsculas, número, símbolo"


@pytest.mark.asyncio
async def test_settings_screen_loads_and_saves_preferences() -> None:
    api = Mock()
    api.get_settings = AsyncMock(
        return_value={"caret": "line", "text_size": "M", "live_stats": "full"}
    )
    api.update_settings = AsyncMock(return_value={"caret": "block"})
    changed = Mock()
    page = Mock()
    screen = SettingsScreen(
        page, "token", PROFILE, Navigation(), on_preferences_changed=changed, api=api
    )
    assert isinstance(screen, FramedScreen)
    screen.build()

    await screen.load()
    await screen.save("caret", "block")

    api.update_settings.assert_awaited_once_with("token", {"caret": "block"})
    assert changed.call_args.args[0]["caret"] == "block"
    texts = _texts(screen.build())
    assert {"Linha", "Bloco", "Sublinhado", "GG", "Essenciais"} <= set(texts)
    assert "Salvo automaticamente · sincronizado com sua conta" in texts


def test_ranking_search_finds_players_by_name_or_username() -> None:
    entries = [_entry(rank, name) for rank, name in enumerate(["vexa", "quillon", "sable"], 1)]
    screen = RankingScreen(PROFILE, Navigation(), entries=entries)
    screen._query = "qui"

    assert [entry["username"] for entry in entries if screen.matches(entry)] == ["quillon"]


def test_profile_lists_the_latest_trainings() -> None:
    stats = {
        "sessions": 1,
        "best_wpm": 70,
        "avg_wpm": 70,
        "avg_accuracy": 97,
        "total_seconds": 60,
        "recent_wpm": [70],
        "best_by_difficulty": {"hard": 70},
        "recent_trainings": [
            {
                "created_at": "2026-11-20T10:00:00+00:00",
                "difficulty": "hard",
                "net_wpm": 70,
                "accuracy": 97.4,
            }
        ],
    }

    texts = _texts(ProfileScreen(PROFILE, Navigation(), stats=stats).show(Mock(), ft.Container()))

    assert "Últimos treinos" in texts
    assert {"Avançado", "97.4%", "20 nov"} <= set(texts)
