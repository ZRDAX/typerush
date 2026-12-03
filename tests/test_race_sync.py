"""Corrida online com atraso de rede: nenhuma tecla pode se perder."""

import json
from uuid import uuid4

import pytest

from backend.app.websocket.manager import MultiplayerManager
from desktop.app.services.multiplayer import MultiplayerConnection
from tests.test_multiplayer_manager import ALICE, BOB, MEMBERS, FakeWebSocket, _start_race


class LaggyWebSocket:
    """Socket falso: guarda o que o app envia e entrega eventos quando o teste manda."""

    def __init__(self) -> None:
        self.sent: list[dict] = []
        self.inbox: list[dict] = []

    async def send(self, message: str) -> None:
        self.sent.append(json.loads(message))

    async def recv(self) -> str:
        return json.dumps(self.inbox.pop(0))


@pytest.mark.asyncio
async def test_late_progress_echo_does_not_rewind_the_key_counter() -> None:
    socket = LaggyWebSocket()
    connection = MultiplayerConnection(socket)
    socket.inbox.append({"type": "snapshot", "self_user_id": "me", "next_sequence": 0})
    await connection.receive()

    for key in "abc":  # três teclas saem antes do primeiro eco chegar
        await connection.send_key(key)
    socket.inbox.append(
        {"type": "player_progress", "user_id": "me", "sequence": 0, "next_sequence": 1}
    )
    await connection.receive()
    await connection.send_key("d")

    # Antes o eco voltava o contador para 1 e o "d" saía repetido (descartado).
    assert [event["seq"] for event in socket.sent] == [0, 1, 2, 3]


@pytest.mark.asyncio
async def test_rejected_key_resyncs_the_player_once() -> None:
    manager, room = MultiplayerManager(), uuid4()
    sockets = {user: FakeWebSocket() for user in (ALICE, BOB)}
    await _start_race(manager, room, sockets)
    alice = sockets[ALICE]
    alice.events.clear()

    await manager.handle_input(room, ALICE, sequence=0, action="key", key="a")
    # O seq 1 se perdeu; os seguintes chegam fora de ordem.
    for sequence in (2, 3):
        response = await manager.handle_input(room, ALICE, sequence=sequence, action="key", key="b")
        assert response["reason"] == "out_of_order"

    snapshots = [event for event in alice.events if event["type"] == "snapshot"]
    assert len(snapshots) == 1  # só um ajuste, mesmo com várias teclas recusadas
    assert snapshots[0]["self_typed_text"] == "a"
    assert snapshots[0]["next_sequence"] == 1

    # O app volta a contar do ponto certo e a corrida segue até o fim.
    accepted = await manager.handle_input(room, ALICE, sequence=1, action="key", key="b")
    assert accepted["type"] == "input_accepted"
    assert manager._rooms[str(room)].game.players[str(ALICE)].session.typed_text == "ab"


@pytest.mark.asyncio
async def test_snapshot_and_progress_carry_player_names() -> None:
    manager, room = MultiplayerManager(), uuid4()
    names = {str(ALICE): "Ana", str(BOB): "Bia"}
    sockets = {ALICE: FakeWebSocket(), BOB: FakeWebSocket()}
    for user, socket in sockets.items():
        await manager.connect(room, user, socket, member_ids=MEMBERS, text="ab", names=names)
    await _start_race(manager, room, {})

    snapshot = [event for event in sockets[ALICE].events if event["type"] == "snapshot"][-1]
    assert {player["name"] for player in snapshot["players"]} >= {"Ana", "Bia"}

    await manager.handle_input(room, BOB, sequence=0, action="key", key="a")
    progress = sockets[ALICE].events[-1]
    assert (progress["type"], progress["name"]) == ("player_progress", "Bia")
