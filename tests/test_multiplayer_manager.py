import asyncio
import time
from uuid import UUID, uuid4

from backend.app.domain.multiplayer import RacePhase
from backend.app.websocket.manager import MultiplayerManager


class FakeWebSocket:
    def __init__(self) -> None:
        self.events: list[dict] = []

    async def send_json(self, event: dict) -> None:
        self.events.append(event)

    async def close(self, code: int = 1000, reason: str = "") -> None:
        pass

    def types(self) -> list[str]:
        return [event["type"] for event in self.events]


ALICE, BOB, CAROL = (UUID(int=1), UUID(int=2), UUID(int=3))
MEMBERS = [str(ALICE), str(BOB), str(CAROL)]


async def _start_race(manager: MultiplayerManager, room_id: UUID, sockets: dict) -> None:
    for user_id, websocket in sockets.items():
        await manager.connect(room_id, user_id, websocket, member_ids=MEMBERS, text="ab")
    state = manager._rooms[str(room_id)]
    state.countdown_task.cancel()
    game = state.game
    game.phase = RacePhase.IN_GAME
    game.started_at = time.monotonic()
    for player in game.players.values():
        player.session.started_at = game.started_at


async def _type(manager: MultiplayerManager, room_id: UUID, user_id: UUID, text: str) -> None:
    for sequence, key in enumerate(text):
        await manager.handle_input(room_id, user_id, sequence=sequence, action="key", key=key)


def test_countdown_waits_for_missing_players_and_shortens_when_room_is_full() -> None:
    async def scenario() -> None:
        manager, room_id = MultiplayerManager(), uuid4()
        await manager.connect(room_id, ALICE, FakeWebSocket(), member_ids=MEMBERS, text="ab")
        await manager.connect(room_id, BOB, FakeWebSocket(), member_ids=MEMBERS, text="ab")
        state = manager._rooms[str(room_id)]
        assert state.game.countdown_ends_at - time.time() > 8

        await manager.connect(room_id, CAROL, FakeWebSocket(), member_ids=MEMBERS, text="ab")
        assert state.game.countdown_ends_at - time.time() <= 3.0
        state.countdown_task.cancel()

    asyncio.run(scenario())


def test_first_player_to_finish_ends_the_race_with_everyones_stats() -> None:
    async def scenario() -> None:
        manager, room_id = MultiplayerManager(), uuid4()
        alice, bob = FakeWebSocket(), FakeWebSocket()
        await _start_race(manager, room_id, {ALICE: alice, BOB: bob})

        await _type(manager, room_id, BOB, "a")
        await _type(manager, room_id, ALICE, "ab")

        assert manager._rooms[str(room_id)].game.phase is RacePhase.COMPLETED
        completed = [event for event in bob.events if event["type"] == "match_completed"]
        assert len(completed) == 1  # Bob não precisa terminar: a corrida acabou para todos
        results = completed[0]["results"]
        assert completed[0]["reason"] == "first_finished"
        assert [(r["user_id"], r["place"], r["completed"]) for r in results][:2] == [
            (str(ALICE), 1, True),
            (str(BOB), 2, False),
        ]
        assert results[1]["progress"] == 50.0

        # Depois do fim, ninguém digita mais.
        late = await manager.handle_input(room_id, BOB, sequence=1, action="key", key="b")
        assert late["reason"] == "match_completed"

    asyncio.run(scenario())


def test_time_up_ends_the_race_and_ranks_by_progress() -> None:
    async def scenario() -> None:
        manager, room_id = MultiplayerManager(), uuid4()
        alice, bob = FakeWebSocket(), FakeWebSocket()
        for user, socket in {ALICE: alice, BOB: bob}.items():
            await manager.connect(room_id, user, socket, member_ids=MEMBERS, text="abcd")
        state = manager._rooms[str(room_id)]
        state.game.countdown_ends_at = time.time()  # largada imediata
        state.game.time_limit = 0.3  # corrida curtinha para o teste
        await asyncio.sleep(0.25)
        await _type(manager, room_id, BOB, "abc")
        await _type(manager, room_id, ALICE, "a")
        await asyncio.wait_for(state.countdown_task, timeout=3)

        completed = [event for event in alice.events if event["type"] == "match_completed"]
        assert completed and completed[0]["reason"] == "time_up"
        assert completed[0]["results"][0]["user_id"] == str(BOB)  # preencheu mais

    asyncio.run(scenario())


def test_match_stays_open_while_nobody_has_finished() -> None:
    async def scenario() -> None:
        manager, room_id = MultiplayerManager(), uuid4()
        alice, bob = FakeWebSocket(), FakeWebSocket()
        await _start_race(manager, room_id, {ALICE: alice, BOB: bob})

        await manager.disconnect(room_id, BOB, bob)
        assert "match_completed" not in alice.types()
        assert manager._rooms[str(room_id)].game.phase is RacePhase.IN_GAME

    asyncio.run(scenario())
