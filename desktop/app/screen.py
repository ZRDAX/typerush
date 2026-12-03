from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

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


@dataclass(frozen=True)
class Navigation:
    """Ações do menu lateral, iguais para todas as telas com moldura."""

    on_home: Callable[[], None] | None = None
    on_practice: Callable[[], None] | None = None
    on_rooms: Callable[[], None] | None = None
    on_ranking: Callable[[], None] | None = None
    on_profile: Callable[[], None] | None = None
    on_settings: Callable[[], None] | None = None


class FramedScreen(Screen):
    """Tela com o menu lateral e o cabeçalho do app (herda de ``Screen``).

    A moldura é montada aqui uma vez; cada subclasse só informa a chave do menu,
    os textos do cabeçalho e implementa ``_body`` com o próprio conteúdo.
    """

    nav_key = "home"
    eyebrow = "TYPERUSH"
    heading = "TypeRush"

    def __init__(self, profile: dict[str, Any], navigation: Navigation) -> None:
        self._profile = profile
        self._navigation = navigation

    def show(self, page: ft.Page, host: ft.Container) -> ft.Control:
        # Mesmo respiro em volta da moldura, venha a tela de onde vier
        # (a tela de salas, por exemplo, zera o espaçamento da página).
        page.padding = 24
        return super().show(page, host)

    def build(self) -> ft.Row:
        from desktop.app.dashboard import (
            BORDER,
            CYAN,
            TEXT,
            build_navigation_sidebar,
            build_profile_chip,
        )

        nav = self._navigation
        sidebar = build_navigation_sidebar(
            self.nav_key,
            on_home=nav.on_home,
            on_practice=nav.on_practice,
            on_rooms=nav.on_rooms,
            on_ranking=nav.on_ranking,
            on_profile=nav.on_profile,
            on_settings=nav.on_settings,
        )
        header = ft.Container(
            padding=ft.Padding.only(bottom=10),
            border=ft.Border.only(bottom=ft.BorderSide(1, BORDER)),
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Column(
                        spacing=1,
                        controls=[
                            ft.Text(self.eyebrow, size=8, color=CYAN, weight=ft.FontWeight.BOLD),
                            ft.Text(self.heading, size=18, color=TEXT, weight=ft.FontWeight.BOLD),
                        ],
                    ),
                    build_profile_chip(self._profile),
                ],
            ),
        )
        return ft.Row(
            expand=True,
            spacing=14,
            vertical_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                sidebar,
                ft.Column(
                    expand=True,
                    spacing=14,
                    scroll=ft.ScrollMode.AUTO,
                    controls=[header, self._body()],
                ),
            ],
        )

    @abstractmethod
    def _body(self) -> ft.Control:
        """Conteúdo próprio da tela, abaixo do cabeçalho."""
