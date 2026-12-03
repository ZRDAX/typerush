from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.app.api.routes.rooms import create_room
from backend.app.api.schemas import RoomCreate, RoomRead, TextDifficulty
from backend.app.core.auth import CurrentUser
from backend.app.core.config import Settings
from backend.app.main import app
from desktop.app.social import _difficulty_label

SETTINGS = Settings(supabase_url="http://supabase", supabase_anon_key="anon")
USER = CurrentUser(id=uuid4(), email=None, access_token="token")


def _snapshot(**extra) -> dict:
    now = datetime.now(UTC).isoformat()
    return {
        "id": str(uuid4()),
        "name": "Sala da Ana",
        "code": "ABCD1234",
        "host_user_id": str(USER.id),
        "status": "waiting",
        "is_private": True,
        "max_players": 4,
        "created_at": now,
        "updated_at": now,
        "members": [],
        "member_count": 1,
        **extra,
    }


def test_room_difficulty_defaults_to_medium_and_rejects_unknown_levels() -> None:
    assert RoomCreate(name="Sala").difficulty is TextDifficulty.MEDIUM
    with pytest.raises(ValidationError):
        RoomCreate(name="Sala", difficulty="impossivel")
    # Salas criadas antes da opção existir não trazem o campo e viram intermediárias.
    assert RoomRead.model_validate(_snapshot()).difficulty is TextDifficulty.MEDIUM


@pytest.mark.asyncio
async def test_host_choice_is_sent_to_the_database(monkeypatch) -> None:
    rpc = AsyncMock(return_value=_snapshot(difficulty="hard"))
    monkeypatch.setattr("backend.app.api.routes.rooms.SupabaseRest.rpc", rpc)

    room = await create_room(
        RoomCreate(name="Sala da Ana", is_private=True, max_players=4, difficulty="hard"),
        USER,
        SETTINGS,
    )

    assert room.difficulty is TextDifficulty.HARD
    rpc.assert_awaited_once_with(
        "room_create",
        payload={
            "p_name": "Sala da Ana",
            "p_is_private": True,
            "p_max_players": 4,
            "p_difficulty": "hard",
            "p_text_mode": "sentences",
        },
    )


def test_race_text_uses_the_level_and_text_type_chosen_by_the_host(monkeypatch) -> None:
    other = str(uuid4())
    room = {
        "id": str(uuid4()),
        "status": "in_game",
        "difficulty": "easy",
        "text_mode": "words",
        "members": [
            {"user_id": str(USER.id), "is_ready": True, "username": "ana"},
            {"user_id": other, "is_ready": True, "username": "bia", "display_name": "Bia"},
        ],
    }
    module = "backend.app.api.routes.multiplayer"
    monkeypatch.setattr(f"{module}.get_settings", lambda: SETTINGS)
    monkeypatch.setattr(f"{module}.verify_supabase_token", AsyncMock(return_value=USER))
    monkeypatch.setattr(f"{module}.SupabaseRest.rpc", AsyncMock(return_value=room))
    generator = Mock()
    generator.return_value.generate.return_value = "texto leve"
    monkeypatch.setattr(f"{module}.text_generator", generator)
    connect, disconnect = AsyncMock(), AsyncMock()
    monkeypatch.setattr(f"{module}.multiplayer_manager.connect", connect)
    monkeypatch.setattr(f"{module}.multiplayer_manager.disconnect", disconnect)

    client = TestClient(app)
    with client.websocket_connect(
        f"/api/v1/rooms/{room['id']}/ws", subprotocols=["typerush", "bearer.token"]
    ):
        pass

    generator.assert_called_once_with("easy", mode="words")
    assert connect.await_args.kwargs["text"] == "texto leve"
    # A corrida mostra o nome de cada jogador, não um pedaço do id.
    assert connect.await_args.kwargs["names"] == {str(USER.id): "ana", other: "Bia"}


def test_rooms_screen_names_the_level_in_portuguese() -> None:
    assert _difficulty_label({"difficulty": "hard"}) == "Avançado"
    assert _difficulty_label({}) == "Intermediário"
