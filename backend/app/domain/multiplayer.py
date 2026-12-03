from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from typerush_core.typing import TypingMetrics, TypingSession

# Tempo da corrida: 1 segundo a cada 2 letras do texto, nunca menos de 1 minuto.
MIN_RACE_SECONDS = 60.0
SECONDS_PER_CHARACTER = 0.5


def race_time_limit(text: str) -> float:
    """Tempo limite da corrida para um texto (vence quem digitar mais até lá)."""
    return max(MIN_RACE_SECONDS, float(math.ceil(len(text) * SECONDS_PER_CHARACTER)))


class RacePhase(StrEnum):
    """Lifecycle of a race. Being a ``str`` it goes into JSON as plain text."""

    WAITING_FOR_PLAYERS = "waiting_for_players"
    COUNTDOWN = "countdown"
    IN_GAME = "in_game"
    COMPLETED = "completed"


class FinishReason(StrEnum):
    """Por que a corrida terminou."""

    FIRST_FINISHED = "first_finished"
    TIME_UP = "time_up"


@dataclass
class MultiplayerPlayer:
    user_id: str
    session: TypingSession
    last_sequence: int = -1
    # Depois de uma tecla recusada o servidor manda o estado certo uma vez e
    # ignora as teclas já a caminho até o cliente voltar a contar do ponto certo.
    desynced: bool = False
    recent_inputs: deque[float] = field(default_factory=deque, repr=False)


@dataclass(frozen=True)
class RaceResult:
    """Desempenho final de um jogador na corrida (imutável)."""

    user_id: str
    place: int
    completed: bool
    progress: float
    net_wpm: float
    accuracy: float
    elapsed_seconds: float
    raw_wpm: float = 0.0
    errors: int = 0
    characters_typed: int = 0

    @classmethod
    def from_metrics(cls, user_id: str, place: int, metrics: TypingMetrics) -> RaceResult:
        return cls(
            user_id=user_id,
            place=place,
            completed=metrics.completed,
            progress=round(metrics.progress, 1),
            net_wpm=round(metrics.net_wpm, 1),
            accuracy=round(metrics.accuracy, 1),
            elapsed_seconds=round(metrics.elapsed_seconds, 1),
            raw_wpm=round(metrics.raw_wpm, 1),
            errors=metrics.errors,
            characters_typed=metrics.characters_typed,
        )

    def to_event(self, name: str | None) -> dict[str, Any]:
        return {
            "user_id": self.user_id,
            "name": name,
            "place": self.place,
            "completed": self.completed,
            "progress": self.progress,
            "net_wpm": self.net_wpm,
            "accuracy": self.accuracy,
            "elapsed_seconds": self.elapsed_seconds,
        }


@dataclass
class MultiplayerRoom:
    room_id: str
    text: str
    players: dict[str, MultiplayerPlayer]
    phase: RacePhase = RacePhase.COUNTDOWN
    countdown_ends_at: float = 0.0
    started_at: float | None = None
    ended_at: float | None = None
    finish_reason: FinishReason | None = None
    time_limit: float = 0.0

    def __post_init__(self) -> None:
        if not self.time_limit:
            self.time_limit = race_time_limit(self.text)

    def remaining_seconds(self, now: float) -> float:
        """Quanto falta para o tempo acabar (``time_limit`` antes da largada)."""
        if self.started_at is None:
            return self.time_limit
        end = self.ended_at if self.ended_at is not None else now
        return max(0.0, self.time_limit - (end - self.started_at))

    def finish(self, now: float, reason: FinishReason) -> bool:
        """Encerra a corrida uma vez só; devolve ``False`` se ela já tinha acabado."""
        if self.phase is not RacePhase.IN_GAME:
            return False
        self.phase = RacePhase.COMPLETED
        self.ended_at = now
        self.finish_reason = reason
        return True

    def results(self, now: float | None = None) -> list[RaceResult]:
        """Classificação: quem completou primeiro, depois quem digitou mais e mais rápido."""
        if self.ended_at is not None:
            now = self.ended_at
        if now is None:
            raise ValueError("Informe o momento atual de uma corrida que não terminou.")
        scored = [
            (user_id, player.session.metrics(now), player.session.completed_at)
            for user_id, player in self.players.items()
        ]
        scored.sort(
            key=lambda item: (
                item[2] is None,  # completou vem antes
                item[2] if item[2] is not None else 0.0,  # quem completou antes
                -item[1].progress,  # depois, quem preencheu mais
                -item[1].net_wpm,
            )
        )
        return [
            RaceResult.from_metrics(user_id, place, metrics)
            for place, (user_id, metrics, _) in enumerate(scored, start=1)
        ]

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
        if self.phase is RacePhase.COMPLETED:
            return "match_completed", None
        if self.phase is not RacePhase.IN_GAME:
            return "game_not_started", None
        if self.remaining_seconds(now) <= 0:
            return "time_up", None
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
