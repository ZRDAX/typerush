from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import flet as ft

from desktop.app.dashboard import (
    BORDER,
    CARD,
    CYAN,
    FAINT,
    MUTED,
    SURFACE,
    TEXT,
    VIOLET,
    build_line_chart_png,
)
from desktop.app.screen import FramedScreen, Navigation
from typerush_core.generator import DIFFICULTY_LABELS

_MONTHS = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")


class ProfileScreen(FramedScreen):
    """Ficha do jogador: identidade, números, evolução recente e recordes."""

    title = "TypeRush · Perfil"
    nav_key = "profile"
    eyebrow = "PERFIL DO JOGADOR"

    def __init__(
        self,
        profile: dict[str, Any],
        navigation: Navigation,
        *,
        stats: dict[str, Any] | None,
        error: str | None = None,
    ) -> None:
        super().__init__(profile, navigation)
        self._stats = stats
        self._error = error

    @property
    def heading(self) -> str:  # type: ignore[override]
        return self._profile.get("display_name") or self._profile.get("username") or "Jogador"

    def _body(self) -> ft.Control:
        if self._stats is None and self._error is None:
            return _message("Carregando seu perfil…")
        if self._error is not None:
            return _message(self._error)
        stats = self._stats or {}
        if not stats.get("sessions"):
            return ft.Column(
                spacing=14,
                controls=[
                    self._identity(stats),
                    _message("Complete um treino para ver suas estatísticas aqui."),
                ],
            )
        return ft.Column(
            spacing=14,
            controls=[
                self._identity(stats),
                self._numbers(stats),
                ft.ResponsiveRow(
                    columns=12,
                    spacing=12,
                    run_spacing=12,
                    controls=[self._performance(stats), self._records(stats)],
                ),
                self._history(stats),
            ],
        )

    def _identity(self, stats: dict[str, Any]) -> ft.Container:
        name = self.heading
        initials = "".join(part[0] for part in name.split()[:2]).upper() or "T"
        rank = stats.get("global_rank")
        return _card(
            ft.Row(
                spacing=16,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(
                        width=64,
                        height=64,
                        border_radius=32,
                        bgcolor="#1C3A3D",
                        border=ft.Border.all(2, CYAN),
                        alignment=ft.Alignment(0, 0),
                        content=ft.Text(initials, size=22, color=CYAN, weight=ft.FontWeight.BOLD),
                    ),
                    ft.Column(
                        expand=True,
                        spacing=2,
                        controls=[
                            ft.Text(name, size=22, color=TEXT, weight=ft.FontWeight.BOLD),
                            ft.Text(
                                f"@{self._profile.get('username', 'jogador')} · "
                                f"{_member_since(self._profile.get('created_at'))}",
                                size=10,
                                color=MUTED,
                            ),
                        ],
                    ),
                    ft.Column(
                        spacing=0,
                        horizontal_alignment=ft.CrossAxisAlignment.END,
                        controls=[
                            ft.Text("RANKING GERAL", size=8, color=MUTED),
                            ft.Text(
                                f"#{rank}" if rank else "—",
                                size=26,
                                color=VIOLET,
                                weight=ft.FontWeight.BOLD,
                            ),
                        ],
                    ),
                ],
            ),
            padding=18,
        )

    def _numbers(self, stats: dict[str, Any]) -> ft.ResponsiveRow:
        tiles = [
            ("Média WPM", f"{stats['avg_wpm']:.0f}", "WPM líquido"),
            ("Melhor WPM", f"{stats['best_wpm']:.0f}", "recorde pessoal"),
            ("Precisão", f"{stats['avg_accuracy']:.1f}%", "média"),
            ("Treinos", str(stats["sessions"]), "concluídos"),
            ("Tempo digitando", _duration(stats.get("total_seconds", 0)), "no total"),
        ]
        return ft.ResponsiveRow(
            columns=10,
            spacing=10,
            run_spacing=10,
            controls=[
                ft.Container(
                    col={ft.ResponsiveRowBreakpoint.XS: 5, ft.ResponsiveRowBreakpoint.MD: 2},
                    content=_card(
                        ft.Column(
                            spacing=3,
                            controls=[
                                ft.Text(label.upper(), size=8, color=MUTED),
                                ft.Text(value, size=24, color=TEXT, weight=ft.FontWeight.BOLD),
                                ft.Text(note, size=8, color=FAINT),
                            ],
                        ),
                        padding=12,
                    ),
                )
                for label, value, note in tiles
            ],
        )

    def _performance(self, stats: dict[str, Any]) -> ft.Container:
        samples = [float(value) for value in stats.get("recent_wpm", [])] or [0.0]
        return ft.Container(
            col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 8},
            content=_card(
                ft.Column(
                    spacing=10,
                    controls=[
                        ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            controls=[
                                ft.Text(
                                    "Desempenho · últimos treinos",
                                    size=12,
                                    color=TEXT,
                                    weight=ft.FontWeight.BOLD,
                                ),
                                ft.Text(f"{len(samples)} treinos", size=9, color=MUTED),
                            ],
                        ),
                        ft.Image(
                            src=build_line_chart_png(samples),
                            height=150,
                            expand=True,
                            fit=ft.BoxFit.FILL,
                            filter_quality=ft.FilterQuality.HIGH,
                        ),
                        ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            controls=[
                                ft.Text("MAIS ANTIGO", size=8, color=FAINT),
                                ft.Text("WPM líquido", size=9, color=VIOLET),
                                ft.Text("MAIS RECENTE", size=8, color=FAINT),
                            ],
                        ),
                    ],
                ),
                padding=16,
            ),
        )

    def _records(self, stats: dict[str, Any]) -> ft.Container:
        best = stats.get("best_by_difficulty") or {}
        rows = [
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Text(label, size=11, color=TEXT),
                    ft.Text(
                        f"{best[key]:.0f} WPM" if key in best else "—",
                        size=13,
                        color=TEXT if key in best else FAINT,
                        weight=ft.FontWeight.BOLD,
                    ),
                ],
            )
            for key, label in DIFFICULTY_LABELS.items()
        ]
        return ft.Container(
            col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 4},
            content=_card(
                ft.Column(
                    spacing=12,
                    controls=[
                        ft.Text(
                            "Recordes por nível", size=12, color=TEXT, weight=ft.FontWeight.BOLD
                        ),
                        ft.Container(height=1, bgcolor=BORDER),
                        *rows,
                    ],
                ),
                padding=16,
            ),
        )

    def _history(self, stats: dict[str, Any]) -> ft.Container:
        trainings = stats.get("recent_trainings") or []
        labels = dict(DIFFICULTY_LABELS)
        rows: list[ft.Control] = [
            ft.Row(
                controls=[
                    ft.Text("NÍVEL", size=8, color=FAINT, expand=3),
                    ft.Text("WPM", size=8, color=FAINT, expand=1, text_align=ft.TextAlign.RIGHT),
                    ft.Text(
                        "PRECISÃO", size=8, color=FAINT, expand=1, text_align=ft.TextAlign.RIGHT
                    ),
                    ft.Text("QUANDO", size=8, color=FAINT, expand=1, text_align=ft.TextAlign.RIGHT),
                ]
            )
        ]
        for item in trainings:
            rows.append(
                ft.Container(
                    padding=ft.Padding.symmetric(vertical=6),
                    border=ft.Border.only(top=ft.BorderSide(1, BORDER)),
                    content=ft.Row(
                        controls=[
                            ft.Row(
                                expand=3,
                                spacing=8,
                                controls=[
                                    ft.Container(
                                        padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                                        border_radius=6,
                                        bgcolor="#1E1A2C",
                                        content=ft.Text("Treino", size=8, color=VIOLET),
                                    ),
                                    ft.Text(
                                        labels.get(item.get("difficulty"), "—"),
                                        size=11,
                                        color=TEXT,
                                    ),
                                ],
                            ),
                            ft.Text(
                                f"{float(item['net_wpm']):.0f}",
                                size=12,
                                color=TEXT,
                                weight=ft.FontWeight.BOLD,
                                expand=1,
                                text_align=ft.TextAlign.RIGHT,
                            ),
                            ft.Text(
                                f"{float(item['accuracy']):.1f}%",
                                size=11,
                                color=MUTED,
                                expand=1,
                                text_align=ft.TextAlign.RIGHT,
                            ),
                            ft.Text(
                                _when(item.get("created_at")),
                                size=10,
                                color=FAINT,
                                expand=1,
                                text_align=ft.TextAlign.RIGHT,
                            ),
                        ]
                    ),
                )
            )
        return _card(
            ft.Column(
                spacing=6,
                controls=[
                    ft.Text("Últimos treinos", size=12, color=TEXT, weight=ft.FontWeight.BOLD),
                    *rows,
                ],
            ),
            padding=16,
        )


def _when(value: Any) -> str:
    """Data curta e relativa, como no histórico do mockup ("há 2 h", "ontem")."""
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return ""
    now = datetime.now(moment.tzinfo or UTC)
    minutes = int((now - moment).total_seconds() // 60)
    if minutes < 1:
        return "agora"
    if minutes < 60:
        return f"há {minutes} min"
    if minutes < 24 * 60:
        return f"há {minutes // 60} h"
    if minutes < 48 * 60:
        return "ontem"
    return f"{moment.day:02d} {_MONTHS[moment.month - 1]}"


def _card(content: ft.Control, *, padding: int) -> ft.Container:
    return ft.Container(
        padding=padding,
        border=ft.Border.all(1, BORDER),
        border_radius=12,
        bgcolor=CARD,
        content=content,
    )


def _message(text: str) -> ft.Container:
    return ft.Container(
        padding=30,
        border=ft.Border.all(1, BORDER),
        border_radius=12,
        bgcolor=SURFACE,
        alignment=ft.Alignment(0, 0),
        content=ft.Text(text, size=11, color=MUTED, text_align=ft.TextAlign.CENTER),
    )


def _member_since(value: Any) -> str:
    try:
        created = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return "no TypeRush"
    return f"no TypeRush desde {_MONTHS[created.month - 1]} de {created.year}"


def _duration(seconds: float) -> str:
    minutes = int(float(seconds) // 60)
    if minutes < 60:
        return f"{minutes} min"
    return f"{minutes // 60} h {minutes % 60:02d} min"
