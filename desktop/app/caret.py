from __future__ import annotations

from abc import ABC, abstractmethod

import flet as ft

BACKGROUND = "#0B0D12"
CYAN = "#42CAD4"


class CaretRenderer(ABC):
    """Draws the not-yet-typed part of a text with the player's caret style.

    ``render`` is a template method: the order is always "caret, then the rest
    of the text". Each subclass decides only how the caret looks and whether it
    sits on top of the next character (abstraction + polymorphism).
    """

    #: Whether the caret is drawn over the next character instead of before it.
    covers_next_character = True

    def render(self, remaining: str, pending_color: str) -> list[ft.TextSpan]:
        if not remaining:
            return []
        rest = remaining[1:] if self.covers_next_character else remaining
        return [
            self._caret(remaining[0], pending_color),
            ft.TextSpan(text=rest, style=ft.TextStyle(color=pending_color)),
        ]

    @abstractmethod
    def _caret(self, next_character: str, pending_color: str) -> ft.TextSpan:
        """Return the span that represents the caret."""


class LineCaret(CaretRenderer):
    covers_next_character = False

    def _caret(self, next_character: str, pending_color: str) -> ft.TextSpan:
        return ft.TextSpan(text="▏", style=ft.TextStyle(color=CYAN, weight=ft.FontWeight.BOLD))


class BlockCaret(CaretRenderer):
    def _caret(self, next_character: str, pending_color: str) -> ft.TextSpan:
        return ft.TextSpan(
            text=next_character,
            style=ft.TextStyle(color=BACKGROUND, bgcolor=CYAN, weight=ft.FontWeight.BOLD),
        )


class UnderlineCaret(CaretRenderer):
    def _caret(self, next_character: str, pending_color: str) -> ft.TextSpan:
        return ft.TextSpan(
            text=next_character,
            style=ft.TextStyle(color=pending_color, decoration=ft.TextDecoration.UNDERLINE),
        )


_RENDERERS: dict[str, type[CaretRenderer]] = {
    "line": LineCaret,
    "block": BlockCaret,
    "underline": UnderlineCaret,
}


def caret_renderer(style: str) -> CaretRenderer:
    """Factory: build the renderer for a saved preference (``line`` by default)."""
    return _RENDERERS.get(style, LineCaret)()
