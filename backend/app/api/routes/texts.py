import random
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.app.api.schemas import TextDifficulty, TypingText
from backend.app.core.config import Settings, get_settings
from backend.app.core.supabase_rest import SupabasePublicRest

router = APIRouter(prefix="/texts", tags=["texts"])
SettingsDep = Annotated[Settings, Depends(get_settings)]


@router.get("/random", response_model=TypingText)
async def get_random_text(
    settings: SettingsDep,
    language: Annotated[str, Query(min_length=2, max_length=10)] = "pt-BR",
    difficulty: TextDifficulty = TextDifficulty.MEDIUM,
    exclude_id: UUID | None = None,
) -> TypingText:
    params = {
        "select": "id,title,content,language,difficulty",
        "is_active": "eq.true",
        "language": f"eq.{language}",
        "difficulty": f"eq.{difficulty.value}",
        "limit": "100",
    }
    if exclude_id is not None:
        params["id"] = f"neq.{exclude_id}"
    rest = SupabasePublicRest(settings)
    rows = await rest.get("typing_texts", params=params)
    if not rows and exclude_id is not None:
        # If this filter has a single active text, keep it available as a fallback.
        params.pop("id")
        rows = await rest.get("typing_texts", params=params)
    if not rows:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active texts match the requested language and difficulty.",
        )
    return TypingText.model_validate(random.choice(rows))
