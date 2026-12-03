from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import flet as ft
import pytest

from backend.app.api.routes.rooms import update_room_settings
from backend.app.api.schemas import RoomSettingsPatch, TextMode
from backend.app.core.auth import CurrentUser
from backend.app.core.config import Settings
from desktop.app.room import RoomScreen
from desktop.app.screen import FramedScreen, Navigation
from tests.test_ranking_profile import _texts
from tests.test_room_difficulty import _snapshot

SETTINGS = Settings(supabase_url="http://supabase", supabase_anon_key="anon")
HOST_ID, GUEST_ID = str(uuid4()), str(uuid4())


def _room(**extra) -> dict:
    members = [
        {"user_id": HOST_ID, "username": "ana", "display_name": "Ana Lima", "is_ready": True},
        {"user_id": GUEST_ID, "username": "beto", "display_name": "Beto", "is_ready": False},
    ]
    return {
        "id": "room-1",
        "name": "Corrida da turma",
        "code": "7K4Q2X9A",
        "host_user_id": HOST_ID,
        "host_username": "ana",
        "is_private": True,
        "max_players": 4,
        "difficulty": "hard",
        "text_mode": "words",
        "members": members,
        "member_count": 2,
        **extra,
    }


def _screen(user_id: str, **callbacks) -> RoomScreen:
    defaults = {name: Mock() for name in ("on_ready", "on_start", "on_leave", "on_settings")}
    defaults["on_copy_code"] = Mock()
    defaults.update(callbacks)
    return RoomScreen({"id": user_id, "username": "x"}, Navigation(), room=_room(), **defaults)


def test_host_sees_editable_settings_names_and_open_seats() -> None:
    screen = _screen(HOST_ID)
    page = Mock()

    texts = _texts(screen.show(page, ft.Container()))

    assert isinstance(screen, FramedScreen) and screen.is_host
    assert page.title == "TypeRush · Sala"
    assert screen.eyebrow == "SALA PRIVADA · VOCÊ É O ANFITRIÃO"
    assert {"Ana Lima", "@beto", "ANFITRIÃO", "SÓ O ANFITRIÃO", "Palavras", "Avançado"} <= set(
        texts
    )
    assert texts.count("Vaga aberta") == 2  # 4 vagas, 2 jogadores
    assert "Aguardando Beto ficar pronto." in texts
    assert not screen.can_start  # Beto ainda não está pronto


def test_guest_sees_the_same_settings_locked() -> None:
    screen = _screen(GUEST_ID)

    texts = _texts(screen.build())

    assert not screen.is_host
    assert screen.eyebrow == "SALA PRIVADA · ANFITRIÃO @ana"
    assert "Definidas por @ana" in texts and "SÓ O ANFITRIÃO" not in texts
    assert "Iniciar corrida" not in texts and "Estou pronto" in texts


@pytest.mark.asyncio
async def test_settings_route_sends_only_what_changed(monkeypatch) -> None:
    rpc = AsyncMock(return_value=_snapshot(text_mode="words"))
    monkeypatch.setattr("backend.app.api.routes.rooms.SupabaseRest.rpc", rpc)
    user = CurrentUser(id=uuid4(), email=None, access_token="token")
    room_id = uuid4()

    room = await update_room_settings(room_id, RoomSettingsPatch(text_mode="words"), user, SETTINGS)

    assert room.text_mode is TextMode.WORDS
    rpc.assert_awaited_once_with(
        "room_update_settings",
        payload={
            "p_room_id": str(room_id),
            "p_difficulty": None,
            "p_text_mode": "words",
            "p_max_players": None,
        },
    )
