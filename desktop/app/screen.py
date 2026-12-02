from __future__ import annotations

from abc import ABC, abstractmethod

import flet as ft


class Screen(ABC):
    """Base class for an app screen.

    Each screen knows its window title and how to build its controls; showing it
    in the window is the same for all of them, so it lives here once.
    """

    title = "TypeRush"

    @abstractmethod
    def build(self) -> ft.Control:
        """Create the screen's controls."""

    def show(self, page: ft.Page, host: ft.Container) -> ft.Control:
        page.title = self.title
        content = self.build()
        host.content = content
        return content
