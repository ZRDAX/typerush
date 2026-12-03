from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from fastapi import HTTPException

from backend.app.api.routes.texts import get_random_text, list_texts, text_catalog
from backend.app.api.schemas import TextDifficulty
from backend.app.core.config import Settings

SAMPLE_TEXT = {
    "id": "30000000-0000-4000-8000-000000000003",
    "title": "Ritmo constante",
    "content": "O ritmo constante ajuda a manter a precisão.",
    "language": "pt-BR",
    "difficulty": "medium",
}
SETTINGS = Settings(supabase_url="http://supabase", supabase_anon_key="anon")


@pytest.fixture(autouse=True)
def _empty_catalog():
    text_catalog.clear()
    yield
    text_catalog.clear()


def _mock_supabase(monkeypatch, rows) -> AsyncMock:
    request = AsyncMock(return_value=rows)
    monkeypatch.setattr("backend.app.api.routes.texts.SupabasePublicRest.get", request)
    return request


@pytest.mark.asyncio
async def test_random_text_selects_an_active_text_matching_filters(monkeypatch) -> None:
    request = _mock_supabase(monkeypatch, [SAMPLE_TEXT])

    response = await get_random_text(SETTINGS)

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
    alternative = {**SAMPLE_TEXT, "id": "30000000-0000-4000-8000-000000000004"}
    _mock_supabase(monkeypatch, [SAMPLE_TEXT, alternative])

    for _ in range(10):
        response = await get_random_text(SETTINGS, exclude_id=UUID(SAMPLE_TEXT["id"]))
        assert response.id == UUID(alternative["id"])


@pytest.mark.asyncio
async def test_random_text_falls_back_when_exclusion_removes_the_only_match(
    monkeypatch,
) -> None:
    _mock_supabase(monkeypatch, [SAMPLE_TEXT])

    response = await get_random_text(SETTINGS, exclude_id=UUID(SAMPLE_TEXT["id"]))

    assert response.id == UUID(SAMPLE_TEXT["id"])


@pytest.mark.asyncio
async def test_random_text_returns_not_found_when_no_seed_text_matches(monkeypatch) -> None:
    _mock_supabase(monkeypatch, [])

    with pytest.raises(HTTPException) as error:
        await get_random_text(SETTINGS)

    assert error.value.status_code == 404


@pytest.mark.asyncio
async def test_catalog_reuses_texts_instead_of_asking_supabase_again(monkeypatch) -> None:
    request = _mock_supabase(monkeypatch, [SAMPLE_TEXT])

    await get_random_text(SETTINGS)
    await get_random_text(SETTINGS)
    texts = await list_texts(SETTINGS, difficulty=TextDifficulty.MEDIUM)

    assert [text.id for text in texts] == [UUID(SAMPLE_TEXT["id"])]
    request.assert_awaited_once()
