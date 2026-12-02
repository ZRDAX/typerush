import pytest

from desktop.app.api_config import LOCAL_API_URL, DesktopApiSettings, is_local


def test_empty_setting_falls_back_to_the_local_server(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TYPERUSH_API_URL", "")
    assert DesktopApiSettings(_env_file=None).api_url == LOCAL_API_URL


def test_environment_variable_points_the_app_to_the_online_server(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TYPERUSH_API_URL", "https://typerush-api.onrender.com/")
    api_url = DesktopApiSettings(_env_file=None).api_url

    assert api_url == "https://typerush-api.onrender.com"
    assert not is_local(api_url)
    assert is_local(LOCAL_API_URL)
