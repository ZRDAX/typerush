from desktop.app.dashboard import build_dashboard
from tests.test_ranking_profile import PROFILE, _texts


def _dashboard(**kwargs):
    noop = lambda *args: None  # noqa: E731
    return _texts(
        build_dashboard(
            PROFILE,
            on_practice=noop,
            on_rooms=noop,
            on_settings=noop,
            on_logout=noop,
            **kwargs,
        )
    )


def test_new_player_has_no_achievement_and_no_rank_yet() -> None:
    texts = _dashboard(sessions=[], rank_loaded=True)

    assert "Conquistado" not in texts  # antes "Primeiro treino" aparecia sempre conquistado
    assert {"0 / 1", "Meta: 1 treino", "Sem posição ainda"} <= set(texts)
    assert "Ainda sem elo" not in texts


def test_first_training_unlocks_the_milestone_and_shows_the_rank() -> None:
    session = {"created_at": "2026-12-03T10:00:00+00:00", "net_wpm": 70, "accuracy": 96.0}

    texts = _dashboard(sessions=[session], global_rank=12, rank_loaded=True)

    assert {"1 / 1", "Conquistado", "96.0%", "#12 no ranking"} <= set(texts)
