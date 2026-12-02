from uuid import uuid4

import pytest
from pydantic import ValidationError

from backend.app.api.schemas import MatchmakingEnqueue, RoomCreate, RoomJoin


def test_room_size_is_limited_to_two_through_eight_players() -> None:
    assert RoomCreate(name="Treino", max_players=2).max_players == 2
    with pytest.raises(ValidationError):
        RoomCreate(name="Invalida", max_players=9)


def test_room_join_requires_exactly_one_identifier() -> None:
    assert RoomJoin(code="AB12CD34").code == "AB12CD34"
    assert RoomJoin(room_id=uuid4()).room_id is not None
    with pytest.raises(ValidationError):
        RoomJoin()
    with pytest.raises(ValidationError):
        RoomJoin(room_id=uuid4(), code="AB12CD34")


def test_matchmaking_limits_group_size() -> None:
    assert MatchmakingEnqueue(preferred_players=8).preferred_players == 8
    with pytest.raises(ValidationError):
        MatchmakingEnqueue(preferred_players=1)
