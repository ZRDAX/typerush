from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from enum import StrEnum

from typerush_core.typing import TypingMetrics, TypingSession


class RacePhase(StrEnum):
    """Lifecycle of a race. Being a ``str`` it goes into JSON as plain text."""

    WAITING_FOR_PLAYERS = "waiting_for_players"
    COUNTDOWN = "countdown"
    IN_GAME = "in_game"
    COMPLETED = "completed"


@dataclass
class MultiplayerPlayer:
    user_id: str
    session: TypingSession
    last_sequence: int = -1
    # Depois de uma tecla recusada o servidor manda o estado certo uma vez e
    # ignora as teclas já a caminho até o cliente voltar a contar do ponto certo.
    desynced: bool = False
    recent_inputs: deque[float] = field(default_factory=deque, repr=False)


@dataclass
class MultiplayerRoom:
    room_id: str
    text: str
    players: dict[str, MultiplayerPlayer]
    phase: RacePhase = RacePhase.COUNTDOWN
    countdown_ends_at: float = 0.0
    started_at: float | None = None

    def apply_input(
        self,
        user_id: str,
        *,
        sequence: int,
        action: str,
        key: str | None,
        now: float,
    ) -> tuple[str, TypingMetrics | None]:
        player = self.players.get(user_id)
        if player is None:
            return "not_a_player", None
        if sequence <= player.last_sequence:
            return "duplicate", None
        if sequence != player.last_sequence + 1:
            return "out_of_order", None
        if self.phase is not RacePhase.IN_GAME:
            return "game_not_started", None
        if player.session.completed_at is not None:
            return "already_completed", None

        while player.recent_inputs and now - player.recent_inputs[0] >= 1.0:
            player.recent_inputs.popleft()
        if len(player.recent_inputs) >= 30:
            return "rate_limited", None

        if action == "backspace" and key is None:
            metrics = player.session.backspace(now)
        elif action == "key" and key is not None:
            try:
                metrics = player.session.type_character(key, now)
            except (ValueError, IndexError):
                return "invalid_input", None
        else:
            return "invalid_input", None

        player.last_sequence = sequence
        player.recent_inputs.append(now)
        return "accepted", metrics
