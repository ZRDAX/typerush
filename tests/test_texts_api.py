from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from fastapi import HTTPException

from backend.app.api.routes.texts import get_random_text
from backend.app.core.config import Settings

SAMPLE_TEXT = {
    "id": "30000000-0000-4000-8000-000000000003",
    "title": "Ritmo constante",
    "content": "O ritmo constante ajuda a manter a precisão.",
    "language": "pt-BR",
    "difficulty": "medium",
}


@pytest.mark.asyncio
async def test_random_text_selects_an_active_text_matching_filters(monkeypatch) -> None:
    request = AsyncMock(return_value=[SAMPLE_TEXT])
    monkeypatch.setattr("backend.app.api.routes.texts.SupabasePublicRest.get", request)

    response = await get_random_text(
        Settings(supabase_url="http://supabase", supabase_anon_key="anon")
    )

    assert response.id == UUID(SAMPLE_TEXT["id"])
    assert response.content == SAMPLE_TEXT["content"]
    request.assert_awaited_once_with(
        "typing_texts",
        params={
            "select": "id,title,content,language,difficulty",
            "is_active": "eq.true",
            "language": "eq.pt-BR",
            "difficulty": "eq.medium",
            "limit": "100",
        },
    )


@pytest.mark.asyncio
async def test_random_text_excludes_the_previous_text_when_an_alternative_exists(
    monkeypatch,
) -> None:
    previous_id = UUID("30000000-0000-4000-8000-000000000002")
    alternative = {**SAMPLE_TEXT, "id": "30000000-0000-4000-8000-000000000004"}
    request = AsyncMock(return_value=[alternative])
    monkeypatch.setattr("backend.app.api.routes.texts.SupabasePublicRest.get", request)

    response = await get_random_text(
        Settings(supabase_url="http://supabase", supabase_anon_key="anon"),
        exclude_id=previous_id,
    )

    assert response.id == UUID(alternative["id"])
    request.assert_awaited_once()
    assert request.await_args.kwargs["params"]["id"] == f"neq.{previous_id}"


@pytest.mark.asyncio
async def test_random_text_falls_back_when_exclusion_removes_the_only_match(
    monkeypatch,
) -> None:
    request = AsyncMock(side_effect=[[], [SAMPLE_TEXT]])
    monkeypatch.setattr("backend.app.api.routes.texts.SupabasePublicRest.get", request)

    response = await get_random_text(
        Settings(supabase_url="http://supabase", supabase_anon_key="anon"),
        exclude_id=UUID(SAMPLE_TEXT["id"]),
    )

    assert response.id == UUID(SAMPLE_TEXT["id"])
    assert request.await_count == 2


@pytest.mark.asyncio
async def test_random_text_returns_not_found_when_no_seed_text_matches(monkeypatch) -> None:
    request = AsyncMock(return_value=[])
    monkeypatch.setattr("backend.app.api.routes.texts.SupabasePublicRest.get", request)

    with pytest.raises(HTTPException) as error:
        await get_random_text(
            Settings(supabase_url="http://supabase", supabase_anon_key="anon")
        )

    assert error.value.status_code == 404
