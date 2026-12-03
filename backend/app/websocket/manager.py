from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from fastapi import WebSocket

from backend.app.core.auth import CurrentUser
from backend.app.domain.multiplayer import (
    FinishReason,
    MultiplayerPlayer,
    MultiplayerRoom,
    RacePhase,
)
from backend.app.websocket.results_store import RaceResultStore, SupabaseRaceResultStore
from typerush_core.typing import TypingSession

_FULL_ROOM_COUNTDOWN = 3.0
_WAIT_FOR_PLAYERS_COUNTDOWN = 10.0
# Recusas em que o servidor já está certo e o cliente não precisa se ajustar.
_NO_RESYNC = {"duplicate", "already_completed", "match_completed", "time_up"}


@dataclass
class RoomConnections:
    sockets: dict[str, WebSocket] = field(default_factory=dict)
    game: MultiplayerRoom | None = None
    countdown_task: asyncio.Task[None] | None = None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    last_activity: float = field(default_factory=time.monotonic)
    names: dict[str, str] = field(default_factory=dict)
    users: dict[str, CurrentUser] = field(default_factory=dict)
    save_task: asyncio.Task[None] | None = None


class MultiplayerManager:
    """Single-process WebSocket room state; persistent results are a Phase 6 concern."""

    def __init__(self, store: RaceResultStore | None = None) -> None:
        self._rooms: dict[str, RoomConnections] = {}
        self._store = store

    async def connect(
        self,
        room_id: UUID,
        user_id: UUID,
        websocket: WebSocket,
        *,
        member_ids: list[str],
        text: str,
        names: dict[str, str] | None = None,
        user: CurrentUser | None = None,
    ) -> None:
        room_key, user_key = str(room_id), str(user_id)
        state = self._rooms.setdefault(room_key, RoomConnections())
        old_socket: WebSocket | None = None
        async with state.lock:
            state.names.update(names or {})
            if user is not None:
                state.users[user_key] = user
            old_socket = state.sockets.get(user_key)
            state.sockets[user_key] = websocket
            state.last_activity = time.monotonic()
            if state.game is None and len(state.sockets) >= 2:
                now = time.time()
                # Give missing players a short window to join instead of starting
                # the race while they are still connecting.
                everyone_here = set(member_ids) <= set(state.sockets)
                state.game = MultiplayerRoom(
                    room_id=room_key,
                    text=text,
                    players={
                        member_id: MultiplayerPlayer(member_id, TypingSession(text))
                        for member_id in member_ids
                    },
                    countdown_ends_at=now
                    + (_FULL_ROOM_COUNTDOWN if everyone_here else _WAIT_FOR_PLAYERS_COUNTDOWN),
                )
                state.countdown_task = asyncio.create_task(self._countdown(room_key))
            elif (
                state.game is not None
                and state.game.phase is RacePhase.COUNTDOWN
                and set(state.game.players) <= set(state.sockets)
            ):
                state.game.countdown_ends_at = min(
                    state.game.countdown_ends_at, time.time() + _FULL_ROOM_COUNTDOWN
                )

        if old_socket is not None and old_socket is not websocket:
            try:
                await old_socket.close(code=4001, reason="Reconnected from another client")
            except RuntimeError:
                pass
        await self._broadcast_snapshots(room_key, state, text)
        await self.broadcast(room_id, {"type": "player_connected", "user_id": user_key})

    async def disconnect(self, room_id: UUID, user_id: UUID, websocket: WebSocket) -> None:
        room_key, user_key = str(room_id), str(user_id)
        state = self._rooms.get(room_key)
        if state is None:
            return
        async with state.lock:
            if state.sockets.get(user_key) is not websocket:
                return
            state.sockets.pop(user_key, None)
            state.last_activity = time.monotonic()
            # A corrida continua na memória: quem reconectar mantém o progresso, e ela
            # termina quando alguém completar o texto ou o tempo acabar.
        await self.broadcast(
            room_id,
            {
                "type": "player_disconnected",
                "user_id": user_key,
                "name": state.names.get(user_key),
            },
        )

    async def handle_input(
        self,
        room_id: UUID,
        user_id: UUID,
        *,
        sequence: int,
        action: str,
        key: str | None,
    ) -> dict[str, Any]:
        room_key, user_key = str(room_id), str(user_id)
        state = self._rooms.get(room_key)
        if state is None:
            return {"type": "input_rejected", "reason": "game_not_ready"}
        async with state.lock:
            game = state.game
            if game is None:
                return {"type": "input_rejected", "reason": "game_not_ready"}
            state.last_activity = time.monotonic()
            now = time.monotonic()
            player = game.players.get(user_key)
            outcome, metrics = game.apply_input(
                user_key,
                sequence=sequence,
                action=action,
                key=key,
                now=now,
            )
            next_sequence = (
                game.players[user_key].last_sequence + 1 if user_key in game.players else 0
            )
            if outcome != "accepted" or metrics is None:
                # Uma vez só: o cliente troca o texto dele pelo do servidor.
                resync = player is not None and outcome not in _NO_RESYNC and not player.desynced
                if resync:
                    player.desynced = True
                rejection = {
                    "type": "input_rejected",
                    "reason": outcome,
                    "expected_sequence": next_sequence,
                }
            else:
                player.desynced = False
                event = {
                    "type": "player_progress",
                    "user_id": user_key,
                    "name": state.names.get(user_key),
                    "sequence": sequence,
                    "next_sequence": sequence + 1,
                    "progress": metrics.progress,
                    "raw_wpm": metrics.raw_wpm,
                    "net_wpm": metrics.net_wpm,
                    "accuracy": metrics.accuracy,
                    "errors": metrics.errors,
                    "corrected_errors": metrics.corrected_errors,
                    "completed": metrics.completed,
                }
                # O primeiro a completar o texto encerra a corrida para todos.
                finished = metrics.completed and game.finish(now, FinishReason.FIRST_FINISHED)
                completed_event = self._end_race(room_key, state) if finished else None
        if outcome != "accepted" or metrics is None:
            if resync:
                await self._send_snapshot(room_key, state, user_key, game.text)
            return rejection
        await self.broadcast(room_id, event)
        if completed_event is not None:
            await self.broadcast(room_id, completed_event)
        return {"type": "input_accepted", "next_sequence": sequence + 1}

    async def broadcast(self, room_id: UUID, event: dict[str, Any]) -> None:
        state = self._rooms.get(str(room_id))
        if state is None:
            return
        for websocket in list(state.sockets.values()):
            try:
                await websocket.send_json(event)
            except (RuntimeError, OSError):
                continue

    async def _broadcast_snapshots(
        self,
        room_key: str,
        state: RoomConnections,
        fallback_text: str,
    ) -> None:
        for user_id in list(state.sockets):
            await self._send_snapshot(room_key, state, user_id, fallback_text)

    async def _send_snapshot(
        self, room_key: str, state: RoomConnections, user_id: str, fallback_text: str
    ) -> None:
        """Estado completo da corrida para um jogador (entrada, reconexão e ajuste)."""
        websocket = state.sockets.get(user_id)
        if websocket is None:
            return
        game = state.game
        own = game.players.get(user_id) if game else None
        snapshot = {
            "type": "snapshot",
            "room_id": room_key,
            "self_user_id": user_id,
            "phase": game.phase if game else RacePhase.WAITING_FOR_PLAYERS,
            "text": game.text if game else fallback_text,
            "countdown_ends_at": game.countdown_ends_at if game else None,
            "connected_user_ids": list(state.sockets),
            "players": self._players_snapshot(game, user_id, state.names) if game else [],
            "self_typed_text": own.session.typed_text if own else "",
            "time_limit": game.time_limit if game else None,
            "remaining_seconds": game.remaining_seconds(time.monotonic()) if game else None,
            "results": self._completed_event(state)["results"]
            if game and game.phase is RacePhase.COMPLETED
            else None,
            "next_sequence": own.last_sequence + 1 if own else 0,
        }
        try:
            await websocket.send_json(snapshot)
        except (RuntimeError, OSError):
            return

    async def cleanup_inactive(self, *, max_idle_seconds: float = 900.0) -> None:
        now = time.monotonic()
        expired = [
            room_id
            for room_id, state in self._rooms.items()
            if not state.sockets and now - state.last_activity >= max_idle_seconds
        ]
        for room_id in expired:
            state = self._rooms.get(room_id)
            if state is None or state.sockets:
                continue
            if state.countdown_task is not None:
                state.countdown_task.cancel()
            self._rooms.pop(room_id, None)

    async def _countdown(self, room_key: str) -> None:
        state = self._rooms.get(room_key)
        if state is None or state.game is None:
            return
        game = state.game
        last_remaining: int | None = None
        while True:
            remaining = max(0, int(game.countdown_ends_at - time.time() + 0.999))
            if remaining != last_remaining:
                await self.broadcast(
                    UUID(room_key),
                    {
                        "type": "countdown",
                        "remaining": remaining,
                        "starts_at": game.countdown_ends_at,
                    },
                )
                last_remaining = remaining
            if remaining == 0:
                break
            await asyncio.sleep(0.1)
        async with state.lock:
            if state.game is not game:
                return
            game.phase = RacePhase.IN_GAME
            game.started_at = time.monotonic()
            for player in game.players.values():
                player.session.started_at = game.started_at
        await self.broadcast(
            UUID(room_key),
            {"type": "race_started", "started_at": time.time(), "time_limit": game.time_limit},
        )
        # Cronômetro: acabou o tempo, vence quem preencheu mais.
        await asyncio.sleep(game.time_limit)
        async with state.lock:
            if state.game is not game or not game.finish(time.monotonic(), FinishReason.TIME_UP):
                return
            completed_event = self._end_race(room_key, state)
        await self.broadcast(UUID(room_key), completed_event)

    def _end_race(self, room_key: str, state: RoomConnections) -> dict[str, Any]:
        """Monta o evento de fim e guarda os resultados em segundo plano (uma vez só)."""
        game = state.game
        if self._store is not None and state.save_task is None:
            state.save_task = asyncio.create_task(
                self._store.save(room_key, game.results(), dict(state.users))
            )
        return self._completed_event(state)

    @staticmethod
    def _completed_event(state: RoomConnections) -> dict[str, Any]:
        """Fim da corrida: motivo e a classificação com as estatísticas de cada um."""
        game = state.game
        return {
            "type": "match_completed",
            "reason": game.finish_reason,
            "results": [
                result.to_event(state.names.get(result.user_id)) for result in game.results()
            ],
        }

    @staticmethod
    def _players_snapshot(
        game: MultiplayerRoom, self_user_id: str, names: dict[str, str]
    ) -> list[dict[str, Any]]:
        return [
            {
                "user_id": user_id,
                "name": names.get(user_id),
                "progress": player.session.metrics(time.monotonic()).progress,
                "completed": player.session.completed_at is not None,
                "next_sequence": player.last_sequence + 1,
                "typed_text": player.session.typed_text if user_id == self_user_id else None,
            }
            for user_id, player in game.players.items()
        ]


multiplayer_manager = MultiplayerManager(SupabaseRaceResultStore())
