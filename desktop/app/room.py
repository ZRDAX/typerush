from __future__ import annotations

from collections.abc import Callable
from typing import Any

import flet as ft

from desktop.app.dashboard import BORDER, CARD, CYAN, FAINT, GREEN, MUTED, SURFACE, TEXT, VIOLET
from desktop.app.screen import FramedScreen, Navigation
from desktop.app.widgets import segmented
from typerush_core.generator import DIFFICULTY_LABELS, TEXT_MODE_LABELS

AMBER = "#E7C35A"
MIN_PLAYERS, MAX_PLAYERS = 2, 8


class RoomScreen(FramedScreen):
    """Sala antes da corrida: código, jogadores e configurações da corrida.

    O anfitrião vê as configurações editáveis; os outros jogadores veem as mesmas
    informações travadas. A tela não fala com a API: cada ação é um callback que
    a tela de salas (``social.py``) recebe e executa.
    """

    title = "TypeRush · Sala"
    nav_key = "race"

    def __init__(
        self,
        profile: dict[str, Any],
        navigation: Navigation,
        *,
        room: dict[str, Any],
        message: str = "",
        on_ready: Callable[[bool], None],
        on_start: Callable[[], None],
        on_leave: Callable[[], None],
        on_settings: Callable[[dict[str, Any]], None],
        on_copy_code: Callable[[str], None],
    ) -> None:
        super().__init__(profile, navigation)
        self._room = room
        self._message = message
        self._on_ready = on_ready
        self._on_start = on_start
        self._on_leave = on_leave
        self._on_settings = on_settings
        self._on_copy_code = on_copy_code

    # --- estado derivado da sala -------------------------------------------------

    @property
    def is_host(self) -> bool:
        return str(self._room["host_user_id"]) == str(self._profile.get("id"))

    @property
    def members(self) -> list[dict[str, Any]]:
        return list(self._room.get("members") or [])

    @property
    def is_ready(self) -> bool:
        own_id = str(self._profile.get("id"))
        return any(str(m["user_id"]) == own_id and m["is_ready"] for m in self.members)

    @property
    def waiting_for(self) -> list[str]:
        """Nomes de quem ainda não está pronto."""
        return [_member_name(m) for m in self.members if not m["is_ready"]]

    @property
    def can_start(self) -> bool:
        return self.is_host and len(self.members) >= MIN_PLAYERS and not self.waiting_for

    @property
    def eyebrow(self) -> str:  # type: ignore[override]
        kind = "SALA PRIVADA" if self._room.get("is_private") else "SALA PÚBLICA"
        if self.is_host:
            return f"{kind} · VOCÊ É O ANFITRIÃO"
        return f"{kind} · ANFITRIÃO @{self._room.get('host_username') or 'jogador'}"

    @property
    def heading(self) -> str:  # type: ignore[override]
        return str(self._room.get("name") or "Sala")

    # --- montagem ----------------------------------------------------------------

    def _body(self) -> ft.Control:
        left: list[ft.Control] = []
        if self._room.get("code"):
            left.append(self._code_card(str(self._room["code"])))
        left.append(self._players_card())
        return ft.ResponsiveRow(
            columns=12,
            spacing=14,
            run_spacing=14,
            controls=[
                ft.Column(
                    col=_cols(8, "lg"),
                    spacing=14,
                    controls=left,
                ),
                ft.Column(
                    col=_cols(4, "lg"),
                    spacing=14,
                    controls=[self._settings_card(), self._actions_card()],
                ),
            ],
        )

    def _code_card(self, code: str) -> ft.Container:
        letters = ft.Row(
            spacing=6,
            wrap=True,
            controls=[
                ft.Container(
                    width=40,
                    height=50,
                    border_radius=8,
                    bgcolor=SURFACE,
                    border=ft.Border.all(1, BORDER),
                    alignment=ft.Alignment(0, 0),
                    content=ft.Text(
                        char,
                        size=24,
                        color=TEXT,
                        weight=ft.FontWeight.BOLD,
                        font_family="JetBrains Mono",
                        font_family_fallback=["Consolas", "monospace"],
                    ),
                )
                for char in code
            ],
        )
        return _card(
            ft.Column(
                spacing=10,
                controls=[
                    ft.Text("CÓDIGO DA SALA", size=8, color=MUTED, weight=ft.FontWeight.BOLD),
                    ft.ResponsiveRow(
                        columns=12,
                        spacing=12,
                        run_spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Container(
                                col={
                                    ft.ResponsiveRowBreakpoint.XS: 12,
                                    ft.ResponsiveRowBreakpoint.MD: 8,
                                },
                                content=letters,
                            ),
                            ft.Container(
                                col={
                                    ft.ResponsiveRowBreakpoint.XS: 12,
                                    ft.ResponsiveRowBreakpoint.MD: 4,
                                },
                                content=ft.Column(
                                    spacing=6,
                                    controls=[
                                        ft.Button(
                                            content=ft.Text("Copiar código", size=11, color=TEXT),
                                            icon=ft.Icons.CONTENT_COPY,
                                            on_click=lambda _: self._on_copy_code(code),
                                            bgcolor="#20232C",
                                            color=TEXT,
                                        ),
                                        ft.Text(
                                            "Mande o código para os amigos entrarem.",
                                            size=9,
                                            color=FAINT,
                                        ),
                                    ],
                                ),
                            ),
                        ],
                    ),
                ],
            )
        )

    def _players_card(self) -> ft.Container:
        members = self.members
        capacity = int(self._room.get("max_players") or len(members))
        ready_count = sum(1 for m in members if m["is_ready"])
        seats: list[ft.Control] = [self._player_seat(member) for member in members]
        seats.extend(_open_seat() for _ in range(max(0, capacity - len(members))))
        return _card(
            ft.Column(
                spacing=12,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Text(
                                f"Jogadores {len(members)} / {capacity}",
                                size=13,
                                color=TEXT,
                                weight=ft.FontWeight.BOLD,
                            ),
                            ft.Text(
                                f"{ready_count} prontos · {len(members) - ready_count} aguardando",
                                size=10,
                                color=MUTED,
                            ),
                        ],
                    ),
                    ft.ResponsiveRow(columns=12, spacing=10, run_spacing=10, controls=seats),
                ],
            )
        )

    def _player_seat(self, member: dict[str, Any]) -> ft.Container:
        is_host = str(member["user_id"]) == str(self._room["host_user_id"])
        own = str(member["user_id"]) == str(self._profile.get("id"))
        name = _member_name(member)
        badges: list[ft.Control] = []
        if is_host:
            badges.append(_badge("ANFITRIÃO", AMBER, "#0B0D12"))
        if own:
            badges.append(_badge("VOCÊ", VIOLET, TEXT))
        ready = bool(member["is_ready"])
        return ft.Container(
            col=_cols(4, "md"),
            height=120,
            padding=12,
            border_radius=10,
            bgcolor=SURFACE,
            border=ft.Border.all(1, CYAN if own else BORDER),
            content=ft.Column(
                spacing=6,
                controls=[
                    ft.Row(
                        spacing=8,
                        controls=[
                            _avatar(name),
                            ft.Column(
                                spacing=1,
                                expand=True,
                                controls=[
                                    ft.Text(
                                        name,
                                        size=12,
                                        color=TEXT,
                                        weight=ft.FontWeight.BOLD,
                                        max_lines=1,
                                        overflow=ft.TextOverflow.ELLIPSIS,
                                    ),
                                    ft.Text(
                                        f"@{member.get('username') or 'jogador'}",
                                        size=9,
                                        color=MUTED,
                                        max_lines=1,
                                        overflow=ft.TextOverflow.ELLIPSIS,
                                    ),
                                ],
                            ),
                        ],
                    ),
                    ft.Row(spacing=4, controls=badges),
                    ft.Container(expand=True),
                    ft.Row(
                        spacing=6,
                        controls=[
                            ft.Container(
                                width=7,
                                height=7,
                                border_radius=4,
                                bgcolor=GREEN if ready else AMBER,
                            ),
                            ft.Text(
                                "Pronto" if ready else "Não está pronto",
                                size=10,
                                color=GREEN if ready else AMBER,
                            ),
                        ],
                    ),
                ],
            ),
        )

    def _settings_card(self) -> ft.Container:
        room = self._room
        difficulty = str(room.get("difficulty") or "medium")
        text_mode = str(room.get("text_mode") or "sentences")
        capacity = int(room.get("max_players") or MIN_PLAYERS)
        if self.is_host:
            tag = _badge("SÓ O ANFITRIÃO", AMBER, "#0B0D12")
            rows = [
                _setting(
                    "Tipo de texto",
                    segmented(
                        TEXT_MODE_LABELS,
                        text_mode,
                        lambda value: self._on_settings({"text_mode": value}),
                    ),
                ),
                _setting(
                    "Nível",
                    segmented(
                        DIFFICULTY_LABELS,
                        difficulty,
                        lambda value: self._on_settings({"difficulty": value}),
                    ),
                ),
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Column(
                            spacing=1,
                            controls=[
                                ft.Text("Máximo de jogadores", size=11, color=TEXT),
                                ft.Text(f"{MIN_PLAYERS} a {MAX_PLAYERS}", size=9, color=FAINT),
                            ],
                        ),
                        self._stepper(capacity),
                    ],
                ),
            ]
        else:
            tag = ft.Text(
                f"Definidas por @{room.get('host_username') or 'anfitrião'}", size=9, color=MUTED
            )
            rows = [
                _locked("Tipo de texto", TEXT_MODE_LABELS.get(text_mode, "Frases")),
                _locked("Nível", DIFFICULTY_LABELS.get(difficulty, "Intermediário")),
                _locked("Idioma", "Português"),
                _locked("Máximo de jogadores", str(capacity)),
            ]
        return _card(
            ft.Column(
                spacing=14,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Text(
                                "Configurações da corrida",
                                size=13,
                                color=TEXT,
                                weight=ft.FontWeight.BOLD,
                            ),
                            tag,
                        ],
                    ),
                    *rows,
                ],
            )
        )

    def _stepper(self, capacity: int) -> ft.Row:
        minimum = max(MIN_PLAYERS, len(self.members))

        def change(delta: int) -> None:
            self._on_settings({"max_players": capacity + delta})

        return ft.Row(
            spacing=4,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.IconButton(
                    icon=ft.Icons.REMOVE,
                    icon_size=16,
                    disabled=capacity <= minimum,
                    on_click=lambda _: change(-1),
                ),
                ft.Text(str(capacity), size=14, color=TEXT, weight=ft.FontWeight.BOLD),
                ft.IconButton(
                    icon=ft.Icons.ADD,
                    icon_size=16,
                    disabled=capacity >= MAX_PLAYERS,
                    on_click=lambda _: change(1),
                ),
            ],
        )

    def _actions_card(self) -> ft.Container:
        waiting = self.waiting_for
        if len(self.members) < MIN_PLAYERS:
            info = "Esperando mais um jogador entrar."
        elif waiting:
            info = f"Aguardando {', '.join(waiting)} ficar pronto."
        else:
            info = "Todos prontos!" + ("" if self.is_host else " Aguardando o anfitrião iniciar.")
        controls: list[ft.Control] = [
            ft.Container(
                padding=10,
                border_radius=8,
                bgcolor=SURFACE,
                border=ft.Border.all(1, BORDER),
                content=ft.Row(
                    spacing=8,
                    controls=[
                        ft.Icon(
                            ft.Icons.HOURGLASS_EMPTY if waiting else ft.Icons.CHECK_CIRCLE,
                            size=16,
                            color=AMBER if waiting else GREEN,
                        ),
                        ft.Text(info, size=10, color=MUTED, expand=True),
                    ],
                ),
            ),
            ft.Button(
                content=ft.Text(
                    "Cancelar pronto" if self.is_ready else "Estou pronto",
                    size=12,
                    color=TEXT,
                    weight=ft.FontWeight.BOLD,
                ),
                on_click=lambda _: self._on_ready(not self.is_ready),
                bgcolor="#20232C" if self.is_ready else VIOLET,
                color=TEXT,
                height=42,
            ),
        ]
        if self.is_host:
            controls.append(
                ft.Button(
                    content=ft.Text("Iniciar corrida", size=12, color=TEXT),
                    on_click=lambda _: self._on_start(),
                    disabled=not self.can_start,
                    bgcolor=CYAN if self.can_start else "#20232C",
                    color=TEXT,
                    height=42,
                )
            )
        if self._message:
            controls.append(ft.Text(self._message, size=10, color="#F29A9A"))
        controls.append(
            ft.TextButton(
                content=ft.Text(
                    "Fechar sala" if self.is_host else "Sair da sala", size=11, color=MUTED
                ),
                on_click=lambda _: self._on_leave(),
            )
        )
        return _card(
            ft.Column(
                spacing=10,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=controls,
            )
        )


def _cols(width: int, breakpoint: str = "md") -> dict[ft.ResponsiveRowBreakpoint, int]:
    """Coluna inteira em telas pequenas e ``width`` de 12 a partir do breakpoint."""
    return {ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint(breakpoint): width}


def _member_name(member: dict[str, Any]) -> str:
    return str(member.get("display_name") or member.get("username") or "Jogador")


def _card(content: ft.Control) -> ft.Container:
    return ft.Container(
        padding=16,
        border_radius=12,
        border=ft.Border.all(1, BORDER),
        bgcolor=CARD,
        content=content,
    )


def _badge(text: str, background: str, color: str) -> ft.Container:
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=6, vertical=1),
        border_radius=6,
        bgcolor=background,
        content=ft.Text(text, size=7, color=color, weight=ft.FontWeight.BOLD),
    )


def _avatar(name: str) -> ft.Container:
    initials = "".join(part[0] for part in name.split()[:2]).upper() or "T"
    return ft.Container(
        width=34,
        height=34,
        border_radius=17,
        bgcolor="#282239",
        alignment=ft.Alignment(0, 0),
        content=ft.Text(initials, size=11, color=VIOLET, weight=ft.FontWeight.BOLD),
    )


def _open_seat() -> ft.Container:
    return ft.Container(
        col=_cols(4, "md"),
        height=120,
        padding=12,
        border_radius=10,
        border=ft.Border.all(1, BORDER),
        alignment=ft.Alignment(0, 0),
        content=ft.Column(
            spacing=4,
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(ft.Icons.ADD, size=18, color=FAINT),
                ft.Text("Vaga aberta", size=10, color=MUTED),
                ft.Text("Envie o código", size=9, color=VIOLET),
            ],
        ),
    )


def _setting(label: str, control: ft.Control) -> ft.Column:
    return ft.Column(spacing=6, controls=[ft.Text(label, size=11, color=TEXT), control])


def _locked(label: str, value: str) -> ft.Row:
    return ft.Row(
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        controls=[
            ft.Text(label, size=11, color=MUTED),
            ft.Text(value, size=11, color=TEXT, weight=ft.FontWeight.BOLD),
        ],
    )
