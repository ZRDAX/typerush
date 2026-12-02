from backend.app.domain.multiplayer import MultiplayerPlayer, MultiplayerRoom
from typerush_core.typing import TypingSession


def make_room() -> MultiplayerRoom:
    return MultiplayerRoom(
        room_id="room-id",
        text="ab",
        players={
            "alice": MultiplayerPlayer("alice", TypingSession("ab")),
            "bob": MultiplayerPlayer("bob", TypingSession("ab")),
        },
        phase="in_game",
    )


def test_player_progress_is_derived_from_server_received_keys() -> None:
    room = make_room()

    outcome, metrics = room.apply_input(
        "alice", sequence=0, action="key", key="a", now=10.0
    )

    assert outcome == "accepted"
    assert metrics is not None
    assert metrics.progress == 50
    assert metrics.errors == 0


def test_out_of_order_and_duplicate_events_do_not_change_progress() -> None:
    room = make_room()

    assert room.apply_input("alice", sequence=1, action="key", key="a", now=10.0)[0] == (
        "out_of_order"
    )
    assert room.apply_input("alice", sequence=0, action="key", key="a", now=10.0)[0] == (
        "accepted"
    )
    assert room.apply_input("alice", sequence=0, action="key", key="b", now=10.1)[0] == (
        "duplicate"
    )
    assert room.players["alice"].session.typed_text == "a"


def test_backspace_corrects_server_counted_typing_error() -> None:
    room = make_room()

    room.apply_input("alice", sequence=0, action="key", key="x", now=10.0)
    outcome, metrics = room.apply_input(
        "alice", sequence=1, action="backspace", key=None, now=10.1
    )

    assert outcome == "accepted"
    assert metrics is not None
    assert metrics.errors == 1
    assert metrics.corrected_errors == 1
    assert metrics.progress == 0


def test_player_cannot_send_additional_keys_after_completing() -> None:
    room = make_room()
    room.apply_input("alice", sequence=0, action="key", key="a", now=10.0)
    room.apply_input("alice", sequence=1, action="key", key="b", now=10.1)

    outcome, metrics = room.apply_input(
        "alice", sequence=2, action="key", key="a", now=10.2
    )

    assert outcome == "already_completed"
    assert metrics is None
