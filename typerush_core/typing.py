from dataclasses import dataclass, field


@dataclass(frozen=True)
class TypingMetrics:
    raw_wpm: float
    net_wpm: float
    accuracy: float
    errors: int
    corrected_errors: int
    characters_typed: int
    progress: float
    elapsed_seconds: float
    completed: bool


@dataclass
class TypingSession:
    target: str
    started_at: float | None = None
    completed_at: float | None = None
    _buffer: list[tuple[str, bool]] = field(default_factory=list, init=False, repr=False)
    _characters_typed: int = field(default=0, init=False, repr=False)
    _correct_characters_typed: int = field(default=0, init=False, repr=False)
    _current_correct_characters: int = field(default=0, init=False, repr=False)
    _errors: int = field(default=0, init=False, repr=False)
    _corrected_errors: int = field(default=0, init=False, repr=False)

    def __post_init__(self) -> None:
        if not self.target:
            raise ValueError("The typing target cannot be empty.")

    @property
    def typed_text(self) -> str:
        return "".join(character for character, _ in self._buffer)

    def type_character(self, character: str, now: float) -> TypingMetrics:
        if len(character) != 1 or character in {"\b", "\r", "\n"}:
            raise ValueError("Provide one printable character at a time.")
        if self.completed_at is not None:
            return self.metrics(now)

        if len(self._buffer) >= len(self.target):
            raise ValueError("The target text is already fully typed; correct it first.")

        if self.started_at is None:
            self.started_at = now
        expected = self.target[len(self._buffer)]
        is_correct = character == expected
        self._buffer.append((character, is_correct))
        self._characters_typed += 1
        if is_correct:
            self._correct_characters_typed += 1
            self._current_correct_characters += 1
        else:
            self._errors += 1

        if len(self._buffer) == len(self.target) and all(correct for _, correct in self._buffer):
            self.completed_at = now
        return self.metrics(now)

    def backspace(self, now: float) -> TypingMetrics:
        if self.completed_at is not None:
            return self.metrics(now)
        if self._buffer:
            _, was_correct = self._buffer.pop()
            if was_correct:
                self._current_correct_characters -= 1
            else:
                self._corrected_errors += 1
        return self.metrics(now)

    def metrics(self, now: float) -> TypingMetrics:
        if self.started_at is None:
            elapsed = 0.0
        else:
            end_time = self.completed_at if self.completed_at is not None else now
            elapsed = max(0.0, end_time - self.started_at)

        minutes = elapsed / 60
        raw_wpm = self._characters_typed / 5 / minutes if minutes > 0 else 0.0
        net_wpm = (
            self._current_correct_characters / 5 / minutes if minutes > 0 else 0.0
        )
        accuracy = (
            self._correct_characters_typed / self._characters_typed * 100
            if self._characters_typed
            else 0.0
        )
        progress = len(self._buffer) / len(self.target) * 100

        return TypingMetrics(
            raw_wpm=raw_wpm,
            net_wpm=net_wpm,
            accuracy=accuracy,
            errors=self._errors,
            corrected_errors=self._corrected_errors,
            characters_typed=self._characters_typed,
            progress=progress,
            elapsed_seconds=elapsed,
            completed=self.completed_at is not None,
        )
