"""Onde o resultado das corridas online fica guardado (histórico e ranking)."""

from __future__ import annotations

import logging
from typing import Protocol

from backend.app.core.auth import CurrentUser
from backend.app.core.config import get_settings
from backend.app.core.supabase_rest import SupabaseRest
from backend.app.domain.multiplayer import RaceResult

logger = logging.getLogger(__name__)


class RaceResultStore(Protocol):
    """Contrato de quem guarda os resultados (o banco real ou um falso nos testes)."""

    async def save(
        self, room_id: str, results: list[RaceResult], users: dict[str, CurrentUser]
    ) -> None: ...


class SupabaseRaceResultStore:
    """Grava o resultado de cada jogador no Supabase com o token dele.

    A função ``race_record_result`` confere no banco se o jogador estava na sala
    e aceita um resultado só por jogador e sala.
    """

    async def save(
        self, room_id: str, results: list[RaceResult], users: dict[str, CurrentUser]
    ) -> None:
        settings = get_settings()
        for result in results:
            user = users.get(result.user_id)
            if user is None:
                continue
            try:
                await SupabaseRest(settings, user).rpc(
                    "race_record_result",
                    payload={
                        "p_room_id": room_id,
                        "p_placement": result.place,
                        "p_completed": result.completed,
                        "p_progress": result.progress,
                        "p_wpm": result.net_wpm,
                        "p_raw_wpm": result.raw_wpm,
                        "p_accuracy": result.accuracy,
                        "p_errors": result.errors,
                        "p_characters_typed": result.characters_typed,
                        "p_elapsed_seconds": result.elapsed_seconds,
                    },
                )
            except Exception:  # Um resultado que falhou não derruba os dos outros.
                logger.exception("race_result_not_saved", extra={"room_id": room_id})
