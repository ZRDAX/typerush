import asyncio
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import UUID

from desktop.app.main import main
from desktop.app.multiplayer import build_multiplayer_race, rejection_message


def test_desktop_shell_builds_its_first_view() -> None:
    page = SimpleNamespace(window=SimpleNamespace(), add=Mock(), run_task=Mock())

    asyncio.run(main(page))

    assert page.title == "TypeRush · Treino"
    assert page.add.call_count == 1
    # Acordar o servidor em segundo plano já na abertura, além das tarefas da tela.
    assert page.run_task.call_count == 3
    assert any(call.args[0].__name__ == "prepare" for call in page.run_task.call_args_list)
    assert page.window.width == 1440
    assert page.window.height == 900
    assert page.window.min_width == 720
    assert page.window.min_height == 620


def test_multiplayer_race_screen_builds_with_room_context() -> None:
    page = SimpleNamespace(add=Mock(), update=Mock(), run_task=Mock(), window=SimpleNamespace())

    asyncio.run(
        build_multiplayer_race(
            page,
            UUID("64f1c9f0-55cd-4b32-a982-5f2bb9065f38"),
            "local-test-token",
        )
    )

    assert page.title == "TypeRush · Partida"
    assert page.add.call_count == 1
    assert page.update.call_count == 1
    assert page.run_task.call_count == 1


def test_race_rejections_show_friendly_messages_and_hide_resyncs() -> None:
    assert rejection_message("out_of_order") is None
    assert rejection_message("duplicate") is None
    assert rejection_message("rate_limited") == (
        "Digitação rápida demais: algumas teclas foram ignoradas."
    )
    assert "_" not in rejection_message("some_new_reason")
