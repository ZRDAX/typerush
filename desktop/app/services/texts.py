from __future__ import annotations

import random
from typing import Any

from desktop.app.services.api_client import ApiClient


class TextLibrary(ApiClient):
    """Training texts kept on the player's machine after the first download.

    Each difficulty is downloaded once (a single request) and every next
    "Novo texto" is picked locally, so changing text is instant.
    """

    # The free server may be asleep: the first request can take up to a minute.
    timeout_seconds = 60.0
    generic_error = "Não foi possível carregar os textos de treino."

    def __init__(self, api_url: str, *, language: str = "pt-BR") -> None:
        super().__init__(api_url)
        self._language = language
        self._texts: dict[str, list[dict[str, Any]]] = {}

    def has_texts(self, difficulty: str) -> bool:
        return bool(self._texts.get(difficulty))

    async def load(self, difficulty: str) -> list[dict[str, Any]]:
        if not self.has_texts(difficulty):
            rows = await self._send(
                "GET",
                "/api/v1/texts",
                None,
                params={"language": self._language, "difficulty": difficulty},
            )
            self._texts[difficulty] = [row for row in rows or [] if row.get("content")]
        return self._texts[difficulty]

    async def random_text(self, difficulty: str, *, exclude_id: str | None = None) -> dict:
        texts = await self.load(difficulty)
        if not texts:
            raise ValueError("Nenhum texto disponível para esta dificuldade.")
        candidates = [text for text in texts if text["id"] != exclude_id] or texts
        return random.choice(candidates)
