import flet as ft

from backend.app.domain.multiplayer import (
    FinishReason,
    MultiplayerPlayer,
    MultiplayerRoom,
    RacePhase,
    race_time_limit,
)
from desktop.app.race_results import RaceResultScreen, format_seconds
from tests.test_ranking_profile import _texts
from typerush_core.typing import TypingSession


def _room(text: str = "abcd") -> MultiplayerRoom:
    players = {
        name: MultiplayerPlayer(name, TypingSession(text)) for name in ("ana", "bia", "caio")
    }
    room = MultiplayerRoom("sala", text, players, phase=RacePhase.IN_GAME, started_at=0.0)
    for player in players.values():
        player.session.started_at = 0.0
    return room


def _type(room: MultiplayerRoom, user: str, text: str, at: float) -> None:
    for index, key in enumerate(text):
        room.players[user].session.type_character(key, at + index * 0.1)


def test_time_limit_grows_with_the_text_but_never_below_one_minute() -> None:
    assert race_time_limit("curto") == 60.0
    assert race_time_limit("x" * 300) == 150.0


def test_results_rank_finishers_first_then_who_typed_more() -> None:
    room = _room()
    _type(room, "bia", "ab", at=1.0)  # metade do texto
    _type(room, "caio", "abcd", at=2.0)  # completou
    _type(room, "ana", "a", at=1.0)

    assert room.finish(5.0, FinishReason.FIRST_FINISHED)
    assert not room.finish(6.0, FinishReason.TIME_UP)  # só termina uma vez

    results = room.results()
    assert [(r.user_id, r.place) for r in results] == [("caio", 1), ("bia", 2), ("ana", 3)]
    assert results[0].completed and results[1].progress == 50.0
    assert room.remaining_seconds(100.0) == room.time_limit - 5.0


def test_result_screen_shows_the_winner_and_each_players_stats() -> None:
    results = [
        {
            "user_id": "u1",
            "name": "Bia",
            "place": 1,
            "completed": True,
            "progress": 100,
            "net_wpm": 72.4,
            "accuracy": 98.2,
            "elapsed_seconds": 41,
        },
        {
            "user_id": "me",
            "name": "Ana",
            "place": 2,
            "completed": False,
            "progress": 63,
            "net_wpm": 51,
            "accuracy": 95.5,
            "elapsed_seconds": 41,
        },
    ]
    screen = RaceResultScreen(results, self_user_id="me", reason="first_finished")

    texts = _texts(screen.build())

    assert screen.headline == "Bia venceu"
    assert "Bia completou o texto primeiro." in texts
    assert {"2º", "Completou", "63%", "72", "98.2%", "00:41", "Você"} <= set(texts)
    assert format_seconds(125) == "02:05"
    assert isinstance(screen.build(), ft.Column)
