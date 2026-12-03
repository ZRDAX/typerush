from unittest.mock import AsyncMock, Mock

import flet as ft
import pytest

from desktop.app.caret import BlockCaret, CaretRenderer, LineCaret, UnderlineCaret, caret_renderer
from desktop.app.results import TrainingResultScreen
from desktop.app.screen import Screen
from desktop.app.services.account import AccountApi
from desktop.app.services.api_client import ApiClient, ApiError
from desktop.app.services.rooms import RoomsApi
from desktop.app.services.texts import TextLibrary
from typerush_core.typing import TypingSession


def _texts(spans: list[ft.TextSpan]) -> list[str]:
    return [span.text for span in spans]


def test_caret_factory_picks_the_renderer_and_falls_back_to_line() -> None:
    assert isinstance(caret_renderer("block"), BlockCaret)
    assert isinstance(caret_renderer("underline"), UnderlineCaret)
    assert isinstance(caret_renderer("unknown"), LineCaret)


def test_each_caret_draws_the_same_text_in_its_own_way() -> None:
    assert _texts(LineCaret().render("abc", "#fff")) == ["▏", "abc"]
    assert _texts(BlockCaret().render("abc", "#fff")) == ["a", "bc"]
    assert _texts(UnderlineCaret().render("abc", "#fff")) == ["a", "bc"]
    assert LineCaret().render("", "#fff") == []


def test_abstract_classes_cannot_be_instantiated() -> None:
    with pytest.raises(TypeError):
        CaretRenderer()  # type: ignore[abstract]
    with pytest.raises(TypeError):
        Screen()  # type: ignore[abstract]


def test_api_clients_share_the_base_class_and_explain_errors_differently() -> None:
    account = AccountApi("http://api.test/")
    rooms = RoomsApi("token", "http://api.test")

    assert isinstance(account, ApiClient) and isinstance(rooms, ApiClient)
    assert account.api_url == "http://api.test"
    assert issubclass(ApiError, RuntimeError)
    assert account._error_message("room_full") == "Não foi possível concluir a operação da conta."
    assert rooms._error_message("room_full") == "A sala está cheia."
    assert rooms._error_message("anything") == "A operação da sala não foi concluída."


def test_result_screen_shows_itself_in_the_host_and_sets_the_title() -> None:
    session = TypingSession("ab")
    session.type_character("a", now=0.0)
    metrics = session.type_character("b", now=1.0)
    page, host = Mock(), ft.Container()

    screen = TrainingResultScreen(
        metrics,
        text_title="Teste",
        wpm_samples=[10.0, 20.0],
        on_replay=Mock(),
        on_new_text=Mock(),
    )
    content = screen.show(page, host)

    assert host.content is content
    assert page.title == "TypeRush · Resultado"


@pytest.mark.asyncio
async def test_text_library_downloads_once_and_avoids_repeating_the_text() -> None:
    texts = [{"id": "a", "content": "primeiro"}, {"id": "b", "content": "segundo"}]
    library = TextLibrary("http://api.test")
    library._send = AsyncMock(return_value=texts)  # type: ignore[method-assign]

    assert not library.has_texts("medium")
    for _ in range(5):
        text = await library.random_text("medium", exclude_id="a")
        assert text["id"] == "b"

    assert library.has_texts("medium")
    library._send.assert_awaited_once()
    assert library._send.await_args.kwargs["params"]["difficulty"] == "medium"
