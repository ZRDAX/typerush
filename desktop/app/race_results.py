from __future__ import annotations

from collections.abc import Callable
from typing import Any

import flet as ft

from desktop.app.screen import Screen

BACKGROUND = "#0B0D12"
CARD = "#13151C"
CARD_SOFT = "#101116"
BORDER = "#20222B"
TEXT = "#F2F3F7"
MUTED = "#898D9A"
FAINT = "#555967"
VIOLET = "#9471FF"
CYAN = "#42CAD4"
GOLD = "#E8C468"

REASONS = {
    "first_finished": "{winner} completou o texto primeiro.",
    "time_up": "O tempo acabou: vence quem digitou mais.",
}


class RaceResultScreen(Screen):
    """Resultado de uma corrida online: vencedor, sua colocação e a tabela de todos."""

    title = "TypeRush · Resultado da corrida"

    def __init__(
        self,
        results: list[dict[str, Any]],
        *,
        self_user_id: str | None,
        reason: str | None,
        on_exit: Callable[[], Any] | None = None,
    ) -> None:
        self._results = sorted(results, key=lambda item: item.get("place", 99))
        self._self_user_id = self_user_id
        self._reason = reason
        self._on_exit = on_exit

    # --- dados ---------------------------------------------------------------------

    def name_of(self, result: dict[str, Any]) -> str:
        if result.get("user_id") == self._self_user_id:
            return "Você"
        return result.get("name") or f"Jogador {str(result.get('user_id', ''))[:8]}"

    @property
    def own(self) -> dict[str, Any] | None:
        return next(
            (item for item in self._results if item.get("user_id") == self._self_user_id), None
        )

    @property
    def headline(self) -> str:
        if not self._results:
            return "Corrida encerrada"
        winner = self._results[0]
        if winner.get("user_id") == self._self_user_id:
            return "Você venceu!"
        return f"{self.name_of(winner)} venceu"

    @property
    def subtitle(self) -> str:
        winner = self.name_of(self._results[0]) if self._results else ""
        return REASONS.get(self._reason or "", "Corrida encerrada.").format(winner=winner)

    # --- montagem ------------------------------------------------------------------

    def build(self) -> ft.Column:
        own = self.own
        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=18,
            controls=[
                self._header(),
                *([self._own_stats(own)] if own else []),
                self._table(),
            ],
        )

    def _header(self) -> ft.ResponsiveRow:
        return ft.ResponsiveRow(
            columns=12,
            run_spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Column(
                    col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 8},
                    spacing=4,
                    controls=[
                        ft.Text(
                            "TYPERUSH · RESULTADO", color=CYAN, size=12, weight=ft.FontWeight.BOLD
                        ),
                        ft.Row(
                            spacing=10,
                            controls=[
                                ft.Icon(ft.Icons.EMOJI_EVENTS, color=GOLD, size=30),
                                ft.Text(
                                    self.headline, color=TEXT, size=28, weight=ft.FontWeight.BOLD
                                ),
                            ],
                        ),
                        ft.Text(self.subtitle, color=MUTED, size=13),
                    ],
                ),
                ft.Row(
                    col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 4},
                    alignment=ft.MainAxisAlignment.END,
                    controls=[
                        ft.Button(
                            content=ft.Text("← Voltar às salas", color=TEXT),
                            on_click=lambda _: self._on_exit() if self._on_exit else None,
                            bgcolor=VIOLET,
                            height=40,
                            visible=self._on_exit is not None,
                        )
                    ],
                ),
            ],
        )

    def _own_stats(self, own: dict[str, Any]) -> ft.ResponsiveRow:
        quarter = {ft.ResponsiveRowBreakpoint.XS: 6, ft.ResponsiveRowBreakpoint.MD: 3}
        stats = [
            ("Sua posição", f"{own.get('place', '—')}º", f"de {len(self._results)} jogadores"),
            ("WPM líquido", f"{float(own.get('net_wpm', 0)):.0f}", "palavras por minuto"),
            ("Precisão", f"{float(own.get('accuracy', 0)):.1f}%", "teclas certas"),
            (
                "Tempo",
                format_seconds(own.get("elapsed_seconds", 0)),
                "texto completo"
                if own.get("completed")
                else f"{float(own.get('progress', 0)):.0f}% do texto",
            ),
        ]
        return ft.ResponsiveRow(
            columns=12,
            spacing=12,
            run_spacing=12,
            controls=[
                ft.Container(
                    col=quarter,
                    padding=16,
                    border_radius=14,
                    border=ft.Border.all(1, BORDER),
                    bgcolor=CARD,
                    content=ft.Column(
                        spacing=4,
                        controls=[
                            ft.Text(label.upper(), size=10, color=MUTED, weight=ft.FontWeight.BOLD),
                            ft.Text(value, size=26, color=TEXT, weight=ft.FontWeight.BOLD),
                            ft.Text(note, size=11, color=MUTED),
                        ],
                    ),
                )
                for label, value, note in stats
            ],
        )

    def _table(self) -> ft.Container:
        header = self._row(
            ["#", "JOGADOR", "PROGRESSO", "WPM", "PRECISÃO", "TEMPO"],
            color=MUTED,
            size=10,
            bold=True,
        )
        rows = [self._player_row(result) for result in self._results]
        return ft.Container(
            padding=ft.Padding.symmetric(horizontal=20, vertical=18),
            border_radius=18,
            border=ft.Border.all(1, BORDER),
            bgcolor=CARD,
            content=ft.Column(
                spacing=8,
                controls=[
                    ft.Text(
                        "CLASSIFICAÇÃO DA CORRIDA", color=MUTED, size=12, weight=ft.FontWeight.BOLD
                    ),
                    # Mesmo recuo das linhas, para os títulos ficarem sobre as colunas.
                    ft.Container(padding=ft.Padding.symmetric(horizontal=13), content=header),
                    ft.Container(height=1, bgcolor=BORDER),
                    *rows,
                ],
            ),
        )

    def _player_row(self, result: dict[str, Any]) -> ft.Container:
        is_self = result.get("user_id") == self._self_user_id
        place = int(result.get("place", 0))
        progress = float(result.get("progress", 0))
        badge = ft.Container(
            width=28,
            height=28,
            border_radius=14,
            alignment=ft.Alignment(0, 0),
            bgcolor=GOLD if place == 1 else "#262832",
            content=ft.Text(
                str(place),
                size=12,
                weight=ft.FontWeight.BOLD,
                color=BACKGROUND if place == 1 else TEXT,
            ),
        )
        progress_cell = ft.Column(
            spacing=4,
            controls=[
                ft.Text(
                    "Completou" if result.get("completed") else f"{progress:.0f}%",
                    size=12,
                    color=CYAN if result.get("completed") else TEXT,
                ),
                ft.ProgressBar(
                    value=max(0.0, min(1.0, progress / 100)),
                    color=CYAN if result.get("completed") else VIOLET,
                    bgcolor="#35333F",
                    bar_height=4,
                ),
            ],
        )
        cells: list[ft.Control] = [
            badge,
            ft.Text(
                self.name_of(result),
                size=13,
                color=TEXT,
                weight=ft.FontWeight.BOLD if is_self else None,
            ),
            progress_cell,
            ft.Text(f"{float(result.get('net_wpm', 0)):.0f}", size=13, color=TEXT),
            ft.Text(f"{float(result.get('accuracy', 0)):.1f}%", size=13, color=TEXT),
            ft.Text(format_seconds(result.get("elapsed_seconds", 0)), size=13, color=TEXT),
        ]
        return ft.Container(
            padding=ft.Padding.symmetric(horizontal=12, vertical=10),
            border_radius=10,
            bgcolor="#1A1830" if is_self else CARD_SOFT,
            border=ft.Border.all(1, "#3A3160" if is_self else CARD_SOFT),
            content=self._row(cells),
        )

    @staticmethod
    def _row(
        cells: list[ft.Control] | list[str],
        *,
        color: str = TEXT,
        size: int = 13,
        bold: bool = False,
    ) -> ft.Row:
        widths = (1, 4, 4, 2, 2, 2)
        controls = [
            ft.Container(
                expand=width,
                alignment=ft.Alignment(-1, 0),
                content=ft.Text(
                    cell, size=size, color=color, weight=ft.FontWeight.BOLD if bold else None
                )
                if isinstance(cell, str)
                else cell,
            )
            for cell, width in zip(cells, widths, strict=True)
        ]
        return ft.Row(
            spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=controls
        )


def format_seconds(seconds: Any) -> str:
    total = max(0, int(float(seconds or 0)))
    minutes, rest = divmod(total, 60)
    return f"{minutes:02d}:{rest:02d}"
