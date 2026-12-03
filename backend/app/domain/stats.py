"""Estatísticas do perfil do jogador, calculadas a partir dos treinos salvos."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

# Quantos treinos recentes alimentam o gráfico de desempenho do perfil.
RECENT_LIMIT = 30


@dataclass(frozen=True)
class PlayerStats:
    """Resumo imutável do desempenho de um jogador.

    Use ``PlayerStats.from_sessions`` (método de fábrica) em vez de montar à mão:
    ele faz todas as contas a partir das linhas da tabela ``solo_sessions``.
    """

    sessions: int = 0
    best_wpm: float = 0.0
    avg_wpm: float = 0.0
    avg_accuracy: float = 0.0
    total_seconds: float = 0.0
    recent_wpm: tuple[float, ...] = ()
    best_by_difficulty: dict[str, float] = field(default_factory=dict)

    @classmethod
    def from_sessions(cls, rows: Iterable[Mapping[str, Any]]) -> PlayerStats:
        """Calcula as estatísticas; ``rows`` vem do mais recente para o mais antigo."""
        sessions = list(rows)
        if not sessions:
            return cls()
        wpms = [float(row["net_wpm"]) for row in sessions]
        accuracies = [float(row["accuracy"]) for row in sessions]
        best_by_difficulty: dict[str, float] = {}
        for row, wpm in zip(sessions, wpms, strict=True):
            difficulty = str(row["difficulty"])
            best_by_difficulty[difficulty] = max(best_by_difficulty.get(difficulty, 0.0), wpm)
        return cls(
            sessions=len(sessions),
            best_wpm=round(max(wpms), 1),
            avg_wpm=round(sum(wpms) / len(wpms), 1),
            avg_accuracy=round(sum(accuracies) / len(accuracies), 1),
            total_seconds=round(sum(float(row["elapsed_seconds"]) for row in sessions), 1),
            # O gráfico lê da esquerda (mais antigo) para a direita (mais recente).
            recent_wpm=tuple(reversed([round(wpm, 1) for wpm in wpms[:RECENT_LIMIT]])),
            best_by_difficulty={key: round(value, 1) for key, value in best_by_difficulty.items()},
        )
