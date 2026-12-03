from __future__ import annotations

from collections.abc import Callable
from typing import Any

import flet as ft

from desktop.app.api_config import API_URL
from desktop.app.caret import caret_renderer
from desktop.app.dashboard import BACKGROUND, BORDER, CARD, CYAN, FAINT, GREEN, MUTED, TEXT, VIOLET
from desktop.app.screen import FramedScreen, Navigation
from desktop.app.services.account import AccountApi
from desktop.app.widgets import segmented

CARET_STYLES = {"line": "Linha", "block": "Bloco", "underline": "Sublinhado"}
TEXT_SIZES = {"S": "P", "M": "M", "L": "G", "XL": "GG"}
LIVE_STATS = {"off": "Ocultas", "minimal": "Essenciais", "full": "Todas"}
_PREVIEW_TEXT = "cada tecla certa aproxima você do próximo recorde"
_PREVIEW_SIZES = {"S": 16, "M": 20, "L": 25, "XL": 30}


class SettingsScreen(FramedScreen):
    """Preferências de digitação com prévia ao vivo (salvas na conta na hora)."""

    title = "TypeRush · Ajustes"
    nav_key = "settings"
    eyebrow = "PREFERÊNCIAS"
    heading = "Ajustes"

    def __init__(
        self,
        page: ft.Page,
        access_token: str,
        profile: dict[str, Any],
        navigation: Navigation,
        *,
        on_preferences_changed: Callable[[dict[str, Any]], None],
        api: AccountApi | None = None,
    ) -> None:
        super().__init__(profile, navigation)
        self._page = page
        self._token = access_token
        self._api = api or AccountApi(API_URL)
        self._on_changed = on_preferences_changed
        self._preferences: dict[str, Any] = {}
        self._loaded = False
        self._status = "Carregando preferências…"
        self._status_color = MUTED
        self._content = ft.Container()

    # --- dados -------------------------------------------------------------------

    async def load(self) -> None:
        try:
            values = await self._api.get_settings(self._token)
        except RuntimeError as error:
            self._set_status(str(error), "#F29A9A")
            return
        self._preferences.update(values)
        self._loaded = True
        self._on_changed(dict(self._preferences))
        self._set_status("Salvo automaticamente · sincronizado com sua conta", GREEN)

    async def save(self, key: str, value: Any) -> None:
        previous = self._preferences.get(key)
        self._preferences[key] = value  # mostra a escolha na hora
        self._set_status("Salvando…", MUTED)
        try:
            updated = await self._api.update_settings(self._token, {key: value})
        except RuntimeError as error:
            self._preferences[key] = previous
            self._set_status(str(error), "#F29A9A")
            return
        self._preferences.update(updated)
        self._on_changed(dict(self._preferences))
        self._set_status("Salvo automaticamente · sincronizado com sua conta", GREEN)

    def _set_status(self, text: str, color: str) -> None:
        self._status, self._status_color = text, color
        self._content.content = self._panel()
        self._page.update()

    def _choose(self, key: str) -> Callable[[Any], None]:
        return lambda value: self._page.run_task(self.save, key, value)

    # --- montagem ----------------------------------------------------------------

    def _body(self) -> ft.Control:
        self._content.content = self._panel()
        return ft.ResponsiveRow(
            columns=12,
            spacing=14,
            run_spacing=14,
            controls=[
                ft.Container(
                    col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 3},
                    padding=12,
                    border_radius=12,
                    border=ft.Border.all(1, BORDER),
                    bgcolor=CARD,
                    content=ft.Column(
                        spacing=6,
                        controls=[
                            ft.Container(
                                padding=ft.Padding.symmetric(horizontal=10, vertical=8),
                                border_radius=7,
                                bgcolor="#22242D",
                                content=ft.Text(
                                    "Digitação", size=11, color=TEXT, weight=ft.FontWeight.BOLD
                                ),
                            ),
                        ],
                    ),
                ),
                ft.Container(
                    col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 9},
                    content=self._content,
                ),
            ],
        )

    def _panel(self) -> ft.Container:
        prefs = self._preferences
        disabled = not self._loaded
        rows = [
            self._row(
                "Estilo do cursor",
                "Como a próxima letra é marcada no texto.",
                segmented(
                    CARET_STYLES,
                    prefs.get("caret", "line"),
                    self._choose("caret"),
                    disabled=disabled,
                ),
            ),
            self._row(
                "Tamanho do texto",
                "Vale para o treino e para as corridas.",
                segmented(
                    TEXT_SIZES,
                    prefs.get("text_size", "M"),
                    self._choose("text_size"),
                    disabled=disabled,
                ),
            ),
            self._row(
                "Métricas ao vivo",
                "Mostra WPM e precisão enquanto você digita.",
                segmented(
                    LIVE_STATS,
                    prefs.get("live_stats", "full"),
                    self._choose("live_stats"),
                    disabled=disabled,
                ),
            ),
            self._row(
                "Parar no erro",
                "Só avança depois de corrigir a letra errada.",
                ft.Row(
                    alignment=ft.MainAxisAlignment.END,
                    controls=[
                        ft.Switch(
                            value=bool(prefs.get("stop_on_error", False)),
                            disabled=disabled,
                            active_color=VIOLET,
                            on_change=lambda event: self._choose("stop_on_error")(
                                event.control.value
                            ),
                        )
                    ],
                ),
            ),
        ]
        return ft.Container(
            padding=18,
            border_radius=12,
            border=ft.Border.all(1, BORDER),
            bgcolor=CARD,
            content=ft.Column(
                spacing=0,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=[
                    self._preview(),
                    ft.Container(height=8),
                    *rows,
                    ft.Container(height=12),
                    self._status_badge(),
                ],
            ),
        )

    def _preview(self) -> ft.Container:
        size = _PREVIEW_SIZES.get(self._preferences.get("text_size", "M"), 20)
        return ft.Container(
            padding=16,
            border_radius=10,
            bgcolor=BACKGROUND,
            border=ft.Border.all(1, BORDER),
            content=ft.Column(
                spacing=8,
                controls=[
                    ft.Text("PRÉVIA", size=8, color=FAINT, weight=ft.FontWeight.BOLD),
                    ft.Text(
                        # Só os trechos coloridos: sem ``value``, senão o texto aparece duas vezes.
                        spans=preview_spans(self._preferences.get("caret", "line")),
                        size=size,
                        font_family="JetBrains Mono",
                        font_family_fallback=["Consolas", "monospace"],
                    ),
                ],
            ),
        )

    @staticmethod
    def _row(title: str, description: str, control: ft.Control) -> ft.Container:
        return ft.Container(
            padding=ft.Padding.symmetric(vertical=12),
            border=ft.Border.only(bottom=ft.BorderSide(1, BORDER)),
            content=ft.ResponsiveRow(
                columns=12,
                run_spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Column(
                        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 7},
                        spacing=2,
                        controls=[
                            ft.Text(title, size=12, color=TEXT, weight=ft.FontWeight.BOLD),
                            ft.Text(description, size=10, color=MUTED),
                        ],
                    ),
                    ft.Container(
                        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 5},
                        content=control,
                    ),
                ],
            ),
        )

    def _status_badge(self) -> ft.Row:
        return ft.Row(
            controls=[
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                    border_radius=8,
                    border=ft.Border.all(1, BORDER),
                    content=ft.Row(
                        spacing=6,
                        tight=True,
                        controls=[
                            ft.Icon(ft.Icons.CHECK, size=14, color=self._status_color),
                            ft.Text(self._status, size=10, color=self._status_color),
                        ],
                    ),
                )
            ]
        )


def build_settings_screen(
    page: ft.Page,
    access_token: str,
    *,
    profile: dict[str, Any] | None = None,
    on_back: Callable[[], None],
    on_practice: Callable[[], None] | None = None,
    on_rooms: Callable[[], None] | None = None,
    on_ranking: Callable[[], None] | None = None,
    on_profile: Callable[[], None] | None = None,
    on_preferences_changed: Callable[[dict[str, Any]], None],
) -> ft.Control:
    """Monta a tela de ajustes e começa a carregar as preferências da conta."""
    screen = SettingsScreen(
        page,
        access_token,
        profile or {},
        Navigation(
            on_home=on_back,
            on_practice=on_practice,
            on_rooms=on_rooms,
            on_ranking=on_ranking,
            on_profile=on_profile,
        ),
        on_preferences_changed=on_preferences_changed,
    )
    page.title = screen.title
    page.padding = 24
    content = screen.build()
    page.run_task(screen.load)
    return content


def preview_spans(caret_style: str) -> list[ft.TextSpan]:
    """Prévia: começo já digitado (ciano), cursor e o resto do texto."""
    next_index = 11
    return [
        ft.TextSpan(text=_PREVIEW_TEXT[:next_index], style=ft.TextStyle(color=CYAN)),
        *caret_renderer(caret_style).render(_PREVIEW_TEXT[next_index:], TEXT),
    ]
