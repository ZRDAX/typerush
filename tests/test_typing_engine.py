import pytest

from typerush_core.typing import TypingSession


def test_empty_session_has_zero_metrics_without_division_errors() -> None:
    metrics = TypingSession("abc").metrics(now=10.0)

    assert metrics.raw_wpm == 0
    assert metrics.net_wpm == 0
    assert metrics.accuracy == 0
    assert metrics.progress == 0
    assert metrics.elapsed_seconds == 0
    assert not metrics.completed


def test_wpm_and_accuracy_follow_the_documented_formulas() -> None:
    session = TypingSession("hi")
    session.type_character("h", now=0.0)
    metrics = session.type_character("x", now=6.0)

    assert metrics.raw_wpm == 4
    assert metrics.net_wpm == 2
    assert metrics.accuracy == 50
    assert metrics.errors == 1
    assert metrics.characters_typed == 2


def test_backspace_tracks_corrected_errors_and_completes_the_text() -> None:
    session = TypingSession("hi")
    session.type_character("h", now=10.0)
    session.type_character("x", now=11.0)

    corrected = session.backspace(now=12.0)
    assert session.typed_text == "h"
    assert corrected.errors == 1
    assert corrected.corrected_errors == 1
    assert corrected.progress == 50

    result = session.type_character("i", now=13.0)
    assert result.completed
    assert result.progress == 100
    assert result.elapsed_seconds == 3
    assert result.raw_wpm == pytest.approx(12)
    assert result.net_wpm == 8
    assert result.accuracy == pytest.approx(200 / 3)


def test_completed_session_freezes_result_and_ignores_extra_input() -> None:
    session = TypingSession("a")
    completed = session.type_character("a", now=5.0)
    after_extra_input = session.type_character("b", now=20.0)

    assert after_extra_input == completed
    assert session.typed_text == "a"


def test_only_one_printable_character_can_be_entered_at_a_time() -> None:
    session = TypingSession("a")

    with pytest.raises(ValueError):
        session.type_character("ab", now=1.0)
    with pytest.raises(ValueError):
        session.type_character("\n", now=1.0)


def test_empty_target_is_rejected() -> None:
    with pytest.raises(ValueError):
        TypingSession("")


def test_typing_past_the_end_with_errors_is_rejected_without_index_error() -> None:
    session = TypingSession("ab")
    session.type_character("a", now=1.0)
    session.type_character("x", now=2.0)

    with pytest.raises(ValueError):
        session.type_character("c", now=3.0)
    assert session.typed_text == "ax"
