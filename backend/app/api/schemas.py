from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Username = Annotated[
    str,
    StringConstraints(min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_]+$"),
]


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProfileCreate(APIModel):
    username: Username
    display_name: str | None = Field(default=None, max_length=60)


class ProfilePatch(APIModel):
    username: Username | None = None
    display_name: str | None = Field(default=None, max_length=60)
    avatar_url: str | None = Field(default=None, max_length=2048)


class UserProfile(APIModel):
    id: UUID
    username: str
    email: str
    display_name: str | None = None
    avatar_url: str | None = None
    created_at: datetime
    updated_at: datetime


class CaretStyle(StrEnum):
    LINE = "line"
    BLOCK = "block"
    UNDERLINE = "underline"


class LiveStatsMode(StrEnum):
    OFF = "off"
    MINIMAL = "minimal"
    FULL = "full"


class ThemeMode(StrEnum):
    DARK = "dark"
    LIGHT = "light"
    SYSTEM = "system"


class TextDifficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class SoloTrainingSessionCreate(APIModel):
    id: UUID
    text_id: UUID | None = None
    text_title: str | None = Field(default=None, max_length=120)
    language: str = Field(min_length=2, max_length=10)
    difficulty: TextDifficulty
    net_wpm: float = Field(ge=0, le=1000, allow_inf_nan=False)
    raw_wpm: float = Field(ge=0, le=1000, allow_inf_nan=False)
    accuracy: float = Field(ge=0, le=100, allow_inf_nan=False)
    elapsed_seconds: float = Field(ge=0, le=86_400, allow_inf_nan=False)
    errors: int = Field(ge=0, le=1_000_000)
    corrected_errors: int = Field(ge=0, le=1_000_000)
    characters_typed: int = Field(ge=0, le=1_000_000)


class SoloTrainingSessionRead(SoloTrainingSessionCreate):
    user_id: UUID
    created_at: datetime


class UserSettingsPatch(APIModel):
    caret: CaretStyle | None = None
    text_size: str | None = Field(default=None, pattern=r"^(S|M|L|XL)$")
    live_stats: LiveStatsMode | None = None
    stop_on_error: bool | None = None
    smooth_caret: bool | None = None
    keystroke_sounds: bool | None = None
    theme: ThemeMode | None = None
    keyboard_layout: str | None = Field(default=None, max_length=30)
    language: str | None = Field(default=None, min_length=2, max_length=10)
    privacy_settings: dict[str, Any] | None = None


class UserSettings(APIModel):
    user_id: UUID
    caret: CaretStyle
    text_size: str
    live_stats: LiveStatsMode
    stop_on_error: bool
    smooth_caret: bool
    keystroke_sounds: bool
    theme: ThemeMode
    keyboard_layout: str
    language: str
    privacy_settings: dict[str, Any]
    updated_at: datetime


class TypingText(APIModel):
    id: UUID
    title: str | None = None
    content: str
    language: str
    difficulty: TextDifficulty


class RoomStatus(StrEnum):
    WAITING = "waiting"
    STARTING = "starting"
    IN_GAME = "in_game"
    CLOSED = "closed"


class RoomMemberStatus(StrEnum):
    JOINED = "joined"
    DISCONNECTED = "disconnected"


class TextMode(StrEnum):
    """Como o texto da corrida é montado (ver ``typerush_core.generator``)."""

    SENTENCES = "sentences"
    WORDS = "words"


class RoomCreate(APIModel):
    name: str = Field(min_length=1, max_length=60)
    is_private: bool = False
    max_players: int = Field(default=8, ge=2, le=8)
    difficulty: TextDifficulty = TextDifficulty.MEDIUM
    text_mode: TextMode = TextMode.SENTENCES


class RoomSettingsPatch(APIModel):
    """Mudanças do anfitrião antes da corrida; campos omitidos ficam como estão."""

    difficulty: TextDifficulty | None = None
    text_mode: TextMode | None = None
    max_players: int | None = Field(default=None, ge=2, le=8)


class RoomJoin(APIModel):
    room_id: UUID | None = None
    code: str | None = Field(default=None, min_length=8, max_length=8)

    @model_validator(mode="after")
    def require_exactly_one_join_key(self) -> "RoomJoin":
        if (self.room_id is None) == (self.code is None):
            raise ValueError("Provide either room_id or code.")
        return self


class RoomReadyPatch(APIModel):
    is_ready: bool


class RoomMemberRead(APIModel):
    user_id: UUID
    username: str | None = None
    display_name: str | None = None
    status: RoomMemberStatus
    is_ready: bool
    joined_at: datetime
    last_seen_at: datetime


class RoomRead(APIModel):
    id: UUID
    name: str
    code: str | None = None
    host_user_id: UUID
    host_username: str | None = None
    status: RoomStatus
    is_private: bool
    max_players: int
    difficulty: TextDifficulty = TextDifficulty.MEDIUM
    text_mode: TextMode = TextMode.SENTENCES
    created_at: datetime
    updated_at: datetime
    members: list[RoomMemberRead]
    member_count: int


class RoomLeaveResult(APIModel):
    left: bool


class QueueStatus(StrEnum):
    WAITING = "waiting"
    MATCHED = "matched"
    CANCELLED = "cancelled"


class MatchmakingEnqueue(APIModel):
    season_id: UUID | None = None
    preferred_players: int = Field(default=8, ge=2, le=8)
    language: str = Field(default="pt-BR", min_length=2, max_length=10)


class MatchmakingQueueRead(APIModel):
    id: UUID
    user_id: UUID
    season_id: UUID | None = None
    rating: int
    status: QueueStatus
    preferred_players: int
    language: str
    room_id: UUID | None = None
    queued_at: datetime
    matched_at: datetime | None = None
    cancelled_at: datetime | None = None


class MatchmakingCancelResult(APIModel):
    cancelled: bool


class LeaderboardPeriod(StrEnum):
    DAY = "day"
    WEEK = "week"
    ALL = "all"


class LeaderboardEntry(APIModel):
    rank: int
    username: str
    display_name: str | None = None
    best_wpm: float
    avg_wpm: float
    avg_accuracy: float
    sessions: int
    races: int = 0
    wins: int = 0
    is_self: bool = False


class RecentTraining(APIModel):
    """Uma linha do histórico do perfil (só o que a tela mostra)."""

    created_at: datetime
    difficulty: TextDifficulty
    net_wpm: float
    accuracy: float


class PlayerStatsRead(APIModel):
    sessions: int
    best_wpm: float
    avg_wpm: float
    avg_accuracy: float
    total_seconds: float
    recent_wpm: list[float]
    best_by_difficulty: dict[str, float]
    global_rank: int | None = None
    recent_trainings: list[RecentTraining] = []
