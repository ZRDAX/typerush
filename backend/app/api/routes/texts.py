import random
import time
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.app.api.schemas import TextDifficulty, TypingText
from backend.app.core.config import Settings, get_settings
from backend.app.core.supabase_rest import SupabasePublicRest

router = APIRouter(prefix="/texts", tags=["texts"])
SettingsDep = Annotated[Settings, Depends(get_settings)]
LanguageQuery = Annotated[str, Query(min_length=2, max_length=10)]


class TextCatalog:
    """Keeps the active texts in memory so most requests skip the trip to Supabase.

    Texts change rarely, so each language/difficulty list is reused for
    ``ttl_seconds`` before being fetched again.
    """

    ttl_seconds = 600.0

    def __init__(self) -> None:
        self._cache: dict[tuple[str, str], tuple[float, list[dict[str, Any]]]] = {}

    async def active_texts(
        self, settings: Settings, language: str, difficulty: TextDifficulty
    ) -> list[dict[str, Any]]:
        key = (language, difficulty.value)
        cached = self._cache.get(key)
        now = time.monotonic()
        if cached is not None and now - cached[0] < self.ttl_seconds:
            return cached[1]
        rows = await SupabasePublicRest(settings).get(
            "typing_texts",
            params={
                "select": "id,title,content,language,difficulty",
                "is_active": "eq.true",
                "language": f"eq.{language}",
                "difficulty": f"eq.{difficulty.value}",
                "limit": "100",
            },
        )
        rows = list(rows or [])
        if rows:
            self._cache[key] = (now, rows)
        return rows

    def clear(self) -> None:
        self._cache.clear()


text_catalog = TextCatalog()


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="No active texts match the requested language and difficulty.",
    )


@router.get("", response_model=list[TypingText])
async def list_texts(
    settings: SettingsDep,
    language: LanguageQuery = "pt-BR",
    difficulty: TextDifficulty = TextDifficulty.MEDIUM,
) -> list[TypingText]:
    """All active texts of a language and difficulty, so the app can pick locally."""
    rows = await text_catalog.active_texts(settings, language, difficulty)
    if not rows:
        raise _not_found()
    return [TypingText.model_validate(row) for row in rows]


@router.get("/random", response_model=TypingText)
async def get_random_text(
    settings: SettingsDep,
    language: LanguageQuery = "pt-BR",
    difficulty: TextDifficulty = TextDifficulty.MEDIUM,
    exclude_id: UUID | None = None,
) -> TypingText:
    rows = await text_catalog.active_texts(settings, language, difficulty)
    if not rows:
        raise _not_found()
    # Avoid repeating the previous text, unless it is the only one available.
    candidates = [row for row in rows if str(row["id"]) != str(exclude_id)] or rows
    return TypingText.model_validate(random.choice(candidates))
