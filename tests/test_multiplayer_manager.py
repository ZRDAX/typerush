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


def test_match_ends_when_a_ready_player_never_connects() -> None:
    async def scenario() -> None:
        manager, room_id = MultiplayerManager(), uuid4()
        alice, bob = FakeWebSocket(), FakeWebSocket()
        await _start_race(manager, room_id, {ALICE: alice, BOB: bob})

        await _type(manager, room_id, ALICE, "ab")
        assert "match_completed" not in alice.types()

        await _type(manager, room_id, BOB, "ab")
        assert "match_completed" in alice.types()
        assert manager._rooms[str(room_id)].game.phase is RacePhase.COMPLETED

    asyncio.run(scenario())


def test_match_ends_when_the_last_unfinished_player_disconnects() -> None:
    async def scenario() -> None:
        manager, room_id = MultiplayerManager(), uuid4()
        alice, bob, carol = FakeWebSocket(), FakeWebSocket(), FakeWebSocket()
        await _start_race(manager, room_id, {ALICE: alice, BOB: bob, CAROL: carol})

        await _type(manager, room_id, ALICE, "ab")
        await _type(manager, room_id, BOB, "ab")
        assert "match_completed" not in alice.types()

        await manager.disconnect(room_id, CAROL, carol)
        assert "match_completed" in alice.types()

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
