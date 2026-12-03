import time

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


class FakeStore:
    def __init__(self) -> None:
        self.saved: list[tuple[str, list, dict]] = []

    async def save(self, room_id, results, users) -> None:
        self.saved.append((room_id, results, users))


def test_finished_race_is_saved_once_with_each_players_account() -> None:
    import asyncio
    from types import SimpleNamespace
    from uuid import uuid4

    from backend.app.websocket.manager import MultiplayerManager
    from tests.test_multiplayer_manager import ALICE, BOB, MEMBERS, FakeWebSocket, _type

    async def scenario() -> FakeStore:
        store = FakeStore()
        manager, room = MultiplayerManager(store), uuid4()
        accounts = {ALICE: SimpleNamespace(id=ALICE), BOB: SimpleNamespace(id=BOB)}
        for user, account in accounts.items():
            await manager.connect(
                room, user, FakeWebSocket(), member_ids=MEMBERS, text="ab", user=account
            )
        state = manager._rooms[str(room)]
        state.countdown_task.cancel()
        state.game.phase = RacePhase.IN_GAME
        state.game.started_at = time.monotonic()
        for player in state.game.players.values():
            player.session.started_at = state.game.started_at

        await _type(manager, room, ALICE, "ab")
        await state.save_task
        return store

    store = asyncio.run(scenario())

    assert len(store.saved) == 1  # uma gravação por corrida
    room_id, results, users = store.saved[0]
    assert results[0].user_id == str(ALICE) and results[0].place == 1
    assert set(users) == {str(ALICE), str(BOB)}  # cada um grava com a própria conta


def test_training_result_has_a_way_back_to_the_dashboard() -> None:
    from unittest.mock import Mock

    from desktop.app.results import TrainingResultScreen
    from typerush_core.typing import TypingMetrics

    metrics = TypingMetrics(50, 48, 96.0, 2, 2, 120, 100.0, 30.0, True)
    go_home = Mock()
    screen = TrainingResultScreen(
        metrics,
        text_title="Treino",
        wpm_samples=[48],
        on_replay=Mock(),
        on_new_text=Mock(),
        on_exit=go_home,
    )
    buttons = [b for b in screen._actions() if b.content.value == "Voltar ao painel"]
    buttons[0].on_click(None)

    go_home.assert_called_once()
    guest = TrainingResultScreen(
        metrics, text_title="Treino", wpm_samples=[48], on_replay=Mock(), on_new_text=Mock()
    )
    assert "Voltar ao painel" not in [b.content.value for b in guest._actions()]


def test_ranking_shows_races_and_wins() -> None:
    from desktop.app.ranking import RankingScreen
    from desktop.app.screen import Navigation
    from tests.test_ranking_profile import PROFILE, _entry

    entries = [_entry(rank, name) for rank, name in enumerate(["a", "b", "c"], 1)]
    entries.append({**_entry(4, "vexa"), "races": 7, "wins": 3})  # fora do pódio, na tabela
    texts = _texts(RankingScreen(PROFILE, Navigation(), entries=entries).build())

    assert {"CORRIDAS", "VITÓRIAS", "7", "3"} <= set(texts)
