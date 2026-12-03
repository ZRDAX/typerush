from __future__ import annotations

from collections.abc import Callable
from typing import Any

import flet as ft

from desktop.app.dashboard import BORDER, CARD, CYAN, FAINT, MUTED, SURFACE, TEXT, VIOLET
from desktop.app.screen import FramedScreen, Navigation

PERIODS = (("day", "Hoje"), ("week", "Semana"), ("all", "Sempre"))
PODIUM_COLORS = {1: "#E7C35A", 2: "#B9C0CC", 3: "#C98A5B"}
# Larguras das colunas da tabela (posição, WPM, média, precisão, treinos).
_COLUMNS = (44, 70, 70, 76, 60, 64, 64)


class RankingScreen(FramedScreen):
    """Ranking dos treinos solo: pódio, tabela e a linha do jogador sempre visível."""

    title = "TypeRush · Ranking"
    nav_key = "ranking"
    eyebrow = "TREINO SOLO · MELHOR WPM LÍQUIDO"
    heading = "Ranking"

    def __init__(
        self,
        profile: dict[str, Any],
        navigation: Navigation,
        *,
        entries: list[dict[str, Any]] | None,
        period: str = "all",
        error: str | None = None,
        on_period: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__(profile, navigation)
        self._entries = entries
        self._period = period
        self._error = error
        self._on_period = on_period
        self._query = ""
        self._table_host = ft.Container()

    @property
    def is_loading(self) -> bool:
        return self._entries is None and self._error is None

    def _body(self) -> ft.Control:
        return ft.Column(
            spacing=14,
            controls=[self._filters(), *self._content()],
        )

    def _filters(self) -> ft.Row:
        def chip(key: str, label: str) -> ft.Container:
            selected = key == self._period
            return ft.Container(
                padding=ft.Padding.symmetric(horizontal=14, vertical=7),
                border_radius=16,
                bgcolor=TEXT if selected else None,
                border=ft.Border.all(1, TEXT if selected else BORDER),
                ink=not selected,
                on_click=(lambda _, k=key: self._on_period(k))
                if self._on_period and not selected
                else None,
                content=ft.Text(label, size=11, color="#0B0D12" if selected else MUTED),
            )

        return ft.Row(
            spacing=8,
            controls=[
                *(chip(key, label) for key, label in PERIODS),
                ft.Container(expand=True),
                ft.TextField(
                    hint_text="Procurar jogador no ranking",
                    prefix_icon=ft.Icons.SEARCH,
                    width=240,
                    height=36,
                    text_size=11,
                    content_padding=ft.Padding.symmetric(horizontal=10, vertical=4),
                    border_radius=8,
                    disabled=not self._entries,
                    on_change=self._search,
                ),
            ],
        )

    def _search(self, event: ft.ControlEvent) -> None:
        self._query = (event.control.value or "").strip().lower()
        self._table_host.content = self._table_for_query()
        self._table_host.update()

    def matches(self, entry: dict[str, Any]) -> bool:
        """Filtro da busca: parte do nome ou do @usuário, sem diferenciar maiúsculas."""
        text = f"{entry.get('display_name') or ''} {entry.get('username') or ''}".lower()
        return self._query in text

    def _content(self) -> list[ft.Control]:
        if self.is_loading:
            return [_message(ft.Icons.HOURGLASS_EMPTY, "Carregando o ranking…")]
        if self._error is not None:
            return [_message(ft.Icons.CLOUD_OFF, self._error)]
        entries = self._entries or []
        if not entries:
            return [
                _message(
                    ft.Icons.EMOJI_EVENTS_OUTLINED,
                    "Ninguém treinou neste período ainda. Faça um treino e seja o primeiro!",
                )
            ]
        top = [entry for entry in entries if not (entry.get("is_self") and entry["rank"] > 50)]
        self._table_host.content = self._table_for_query()
        return [self._podium(top[:3]), self._table_host]

    def _table_for_query(self) -> ft.Container:
        entries = self._entries or []
        top = [entry for entry in entries if not (entry.get("is_self") and entry["rank"] > 50)]
        own_outside = [entry for entry in entries if entry.get("is_self") and entry["rank"] > 50]
        if self._query:  # buscando: procura em todo mundo, inclusive no pódio
            return self._table([e for e in top if self.matches(e)], own_outside, searching=True)
        return self._table(top[3:], own_outside)

    def _podium(self, leaders: list[dict[str, Any]]) -> ft.ResponsiveRow:
        # Mesma ordem do mockup: 2º à esquerda, 1º no centro (destacado), 3º à direita.
        by_rank = {index + 1: entry for index, entry in enumerate(leaders)}
        order = [place for place in (2, 1, 3) if place in by_rank]
        return ft.ResponsiveRow(
            columns=12,
            spacing=10,
            run_spacing=10,
            controls=[self._podium_card(place, by_rank[place]) for place in order],
        )

    def _podium_card(self, place: int, entry: dict[str, Any]) -> ft.Container:
        color = PODIUM_COLORS[place]
        is_first = place == 1
        return ft.Container(
            col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 4},
            padding=ft.Padding.symmetric(horizontal=16, vertical=20 if is_first else 14),
            border_radius=12,
            bgcolor="#1C1A24" if is_first else CARD,
            border=ft.Border.all(1, color if is_first else BORDER),
            content=ft.Row(
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Text(str(entry["rank"]), size=34, color=color, weight=ft.FontWeight.BOLD),
                    _avatar(entry),
                    ft.Column(
                        expand=True,
                        spacing=1,
                        controls=[
                            ft.Text(_name(entry), size=13, color=TEXT, weight=ft.FontWeight.BOLD),
                            ft.Text(
                                f"{entry['avg_accuracy']:.1f}% precisão · "
                                f"{entry['sessions']} treinos · "
                                f"{entry.get('wins', 0)} vitórias",
                                size=9,
                                color=MUTED,
                            ),
                        ],
                    ),
                    ft.Column(
                        spacing=0,
                        horizontal_alignment=ft.CrossAxisAlignment.END,
                        controls=[
                            ft.Text(
                                f"{entry['best_wpm']:.0f}",
                                size=24,
                                color=TEXT,
                                weight=ft.FontWeight.BOLD,
                            ),
                            ft.Text("WPM", size=9, color=CYAN),
                        ],
                    ),
                ],
            ),
        )

    def _table(
        self,
        rows: list[dict[str, Any]],
        own_outside: list[dict[str, Any]],
        *,
        searching: bool = False,
    ) -> ft.Container:
        header = _row(
            [
                "POSIÇÃO",
                "JOGADOR",
                "MELHOR",
                "MÉDIA",
                "PRECISÃO",
                "TREINOS",
                "CORRIDAS",
                "VITÓRIAS",
            ],
            color=FAINT,
            size=8,
        )
        body: list[ft.Control] = [header]
        if not rows and not own_outside:
            body.append(
                ft.Container(
                    padding=14,
                    content=ft.Text(
                        "Nenhum jogador com esse nome no ranking."
                        if searching
                        else "Só o pódio por enquanto. Chame os amigos para treinar!",
                        size=10,
                        color=MUTED,
                    ),
                )
            )
        body.extend(_entry_row(entry) for entry in rows)
        if own_outside:
            body.append(ft.Container(height=1, bgcolor=BORDER))
            body.extend(_entry_row(entry) for entry in own_outside)
        return ft.Container(
            padding=ft.Padding.symmetric(horizontal=6, vertical=6),
            border=ft.Border.all(1, BORDER),
            border_radius=12,
            bgcolor=CARD,
            content=ft.Column(spacing=2, controls=[*body, self._footer(len(rows), searching)]),
        )

    def _footer(self, shown: int, searching: bool) -> ft.Container:
        ranked = len([e for e in self._entries or [] if e["rank"] <= 50])
        text = (
            f"{shown} resultado(s) para “{self._query}”"
            if searching
            else (
                f"Mostrando os {ranked} primeiros colocados · melhor resultado de cada jogador"
                " em treinos e corridas online"
            )
        )
        return ft.Container(
            padding=ft.Padding.only(left=10, top=8, bottom=4),
            border=ft.Border.only(top=ft.BorderSide(1, BORDER)),
            content=ft.Text(text, size=9, color=FAINT),
        )


def _name(entry: dict[str, Any]) -> str:
    return entry.get("display_name") or entry.get("username") or "jogador"


def _avatar(entry: dict[str, Any], size: int = 34) -> ft.Container:
    initials = "".join(part[0] for part in _name(entry).split()[:2]).upper() or "T"
    return ft.Container(
        width=size,
        height=size,
        border_radius=size / 2,
        bgcolor="#282239",
        alignment=ft.Alignment(0, 0),
        content=ft.Text(initials, size=size * 0.32, color=VIOLET, weight=ft.FontWeight.BOLD),
    )


def _row(cells: list[ft.Control | str], *, color: str = TEXT, size: int = 11) -> ft.Container:
    def cell(value: ft.Control | str) -> ft.Control:
        return ft.Text(value, size=size, color=color) if isinstance(value, str) else value

    rank, player, *numbers = cells
    widths = list(_COLUMNS)
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=10, vertical=6),
        content=ft.Row(
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(width=widths[0], content=cell(rank)),
                ft.Container(expand=True, content=cell(player)),
                *(
                    ft.Container(width=width, alignment=ft.Alignment(1, 0), content=cell(value))
                    for width, value in zip(widths[1:], numbers, strict=True)
                ),
            ],
        ),
    )


def _entry_row(entry: dict[str, Any]) -> ft.Container:
    is_self = bool(entry.get("is_self"))
    player = ft.Row(
        spacing=8,
        controls=[
            _avatar(entry, 26),
            ft.Text(_name(entry), size=11, color=TEXT, weight=ft.FontWeight.BOLD),
            ft.Text(f"@{entry.get('username', '')}", size=9, color=MUTED),
            *(
                [
                    ft.Container(
                        padding=ft.Padding.symmetric(horizontal=6, vertical=1),
                        border_radius=6,
                        bgcolor=VIOLET,
                        content=ft.Text("VOCÊ", size=8, color=TEXT, weight=ft.FontWeight.BOLD),
                    )
                ]
                if is_self
                else []
            ),
        ],
    )
    row = _row(
        [
            str(entry["rank"]),
            player,
            f"{entry['best_wpm']:.0f}",
            f"{entry['avg_wpm']:.0f}",
            f"{entry['avg_accuracy']:.1f}%",
            str(entry["sessions"]),
            str(entry.get("races", 0)),
            str(entry.get("wins", 0)),
        ]
    )
    row.bgcolor = "#1E1A2C" if is_self else None
    row.border_radius = 8
    return row


def _message(icon: str, text: str) -> ft.Container:
    return ft.Container(
        padding=30,
        border=ft.Border.all(1, BORDER),
        border_radius=12,
        bgcolor=SURFACE,
        alignment=ft.Alignment(0, 0),
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8,
            controls=[
                ft.Icon(icon, size=28, color=MUTED),
                ft.Text(text, size=11, color=MUTED, text_align=ft.TextAlign.CENTER),
            ],
        ),
    )
