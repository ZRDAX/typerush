from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

import flet as ft

from desktop.app.api_config import API_URL
from desktop.app.race_results import RaceResultScreen, format_seconds
from desktop.app.services.multiplayer import MultiplayerConnection

BACKGROUND = "#0B0D12"
CARD = "#13151C"
CARD_SOFT = "#101116"
TEXT = "#F2F3F7"
MUTED = "#898D9A"
VIOLET = "#9471FF"
CYAN = "#42CAD4"

# Sequence resyncs are handled automatically by the connection and need no message.
_SILENT_REJECTIONS = {"duplicate", "out_of_order", "match_completed"}
_REJECTION_MESSAGES = {
    "rate_limited": "Digitação rápida demais: algumas teclas foram ignoradas.",
    "game_not_started": "Aguarde a largada para começar a digitar.",
    "game_not_ready": "Aguarde a largada para começar a digitar.",
    "already_completed": "Você já concluiu a corrida.",
    "time_up": "O tempo acabou.",
    "invalid_key": "Esse caractere não é aceito na corrida.",
}
_DEFAULT_REJECTION_MESSAGE = "Uma tecla não foi registrada. Continue digitando."


def rejection_message(reason: str | None) -> str | None:
    """Translate a server rejection code into a short message for the player."""
    if reason in _SILENT_REJECTIONS:
        return None
    return _REJECTION_MESSAGES.get(reason or "", _DEFAULT_REJECTION_MESSAGE)


async def build_multiplayer_race(
    page: ft.Page,
    room_id: UUID,
    access_token: str,
    *,
    api_url: str = API_URL,
    screen_host: ft.Container | None = None,
    on_exit: Callable[[], Awaitable[None]] | None = None,
) -> None:
    """Build the live race view for a room started through the REST API."""
    page.title = "TypeRush · Partida"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = BACKGROUND
    page.padding = 24
    page.theme = ft.Theme(color_scheme_seed=VIOLET, font_family="Mulish")
    page.window.width = 1440
    page.window.height = 900
    page.window.min_width = 720
    page.window.min_height = 620

    connection: MultiplayerConnection | None = None
    target = ""
    input_value = ""
    race_started = False
    self_user_id: str | None = None
    players_state: dict[str, dict[str, Any]] = {}
    exit_requested = False
    race_deadline: float | None = None  # relógio local (loop) em que o tempo acaba
    clock_task: asyncio.Task[None] | None = None
    results_shown = False

    status = ft.Text("Conectando à sala…", color=MUTED, size=15)
    clock = ft.Text(
        "--:--",
        color=TEXT,
        size=24,
        weight=ft.FontWeight.BOLD,
        font_family="JetBrains Mono",
        font_family_fallback=["Consolas", "monospace"],
        tooltip="Tempo restante: ao acabar, vence quem digitou mais",
    )
    body = ft.Container(expand=True)
    countdown = ft.Text("Aguardando jogadores", color=VIOLET, size=24, weight=ft.FontWeight.BOLD)
    target_view = ft.Text(
        "",
        size=24,
        font_family="JetBrains Mono",
        font_family_fallback=["Consolas", "monospace"],
        color="#767B88",
        max_lines=8,
    )
    input_field = ft.TextField(
        label="Digite o texto da corrida",
        disabled=True,
        autofocus=True,
        counter=ft.Container(height=0, width=0),
        text_size=20,
        border_color=VIOLET,
        focused_border_color=CYAN,
        cursor_color=CYAN,
        on_change=None,
    )
    progress_list = ft.Column(spacing=10)

    def render_target(typed: str) -> None:
        spans: list[ft.TextSpan] = []
        correct_end = 0
        while (
            correct_end < len(typed)
            and correct_end < len(target)
            and typed[correct_end] == target[correct_end]
        ):
            correct_end += 1
        if correct_end:
            spans.append(
                ft.TextSpan(
                    text=target[:correct_end],
                    style=ft.TextStyle(color=CYAN, weight=ft.FontWeight.BOLD),
                )
            )
        wrong_end = min(len(typed), len(target))
        if wrong_end > correct_end:
            spans.append(
                ft.TextSpan(
                    text=target[correct_end:wrong_end],
                    style=ft.TextStyle(color="#F29A9A", bgcolor="#48272D"),
                )
            )
        if len(typed) < len(target):
            spans.append(
                ft.TextSpan(text=target[len(typed) :], style=ft.TextStyle(color="#777481"))
            )
        target_view.spans = spans

    def render_players(players: list[dict[str, Any]]) -> None:
        progress_list.controls = []
        for player in players:
            percent = float(player.get("progress", 0))
            progress_list.controls.append(
                ft.Container(
                    padding=14,
                    border_radius=12,
                    bgcolor=CARD_SOFT,
                    content=ft.Column(
                        spacing=6,
                        controls=[
                            ft.Row(
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                controls=[
                                    ft.Text(
                                        "Você" if player.get("self") else _player_name(player),
                                        color=TEXT,
                                        size=13,
                                    ),
                                    ft.Text(
                                        "Concluído"
                                        if player.get("completed")
                                        else f"{percent:.0f}%",
                                        color=CYAN if player.get("completed") else MUTED,
                                        size=13,
                                    ),
                                ],
                            ),
                            ft.ProgressBar(
                                value=max(0.0, min(1.0, percent / 100)),
                                color=CYAN if player.get("completed") else VIOLET,
                                bgcolor="#35333F",
                            ),
                        ],
                    ),
                )
            )

    async def send_input(event: ft.ControlEvent) -> None:
        nonlocal input_value
        new_value = event.control.value or ""
        if connection is None or not race_started:
            event.control.value = input_value
            page.update()
            return
        if new_value.startswith(input_value):
            added = new_value[len(input_value) :]
            try:
                for character in added:
                    await connection.send_key(character)
                input_value = new_value
                render_target(input_value)
            except (ValueError, OSError):
                event.control.value = input_value
        elif input_value.startswith(new_value):
            removed = len(input_value) - len(new_value)
            try:
                for _ in range(removed):
                    await connection.send_backspace()
                input_value = new_value
                render_target(input_value)
            except OSError:
                event.control.value = input_value
        else:
            event.control.value = input_value
        page.update()

    input_field.on_change = send_input

    def start_clock(remaining: float) -> None:
        """Cronômetro regressivo a partir do tempo que o servidor informou."""
        nonlocal race_deadline, clock_task
        race_deadline = asyncio.get_running_loop().time() + max(0.0, float(remaining))
        clock.value = format_seconds(remaining)
        if clock_task is None or clock_task.done():
            clock_task = asyncio.create_task(tick_clock())

    async def tick_clock() -> None:
        while race_deadline is not None and not results_shown and not exit_requested:
            left = race_deadline - asyncio.get_running_loop().time()
            clock.value = format_seconds(left + 0.999)
            clock.color = "#F29A9A" if left <= 10 else TEXT
            page.update()
            if left <= 0:
                return
            await asyncio.sleep(0.25)

    def show_results(results: list[dict[str, Any]], reason: str | None) -> None:
        nonlocal results_shown, race_started
        results_shown, race_started = True, False
        input_field.disabled = True
        screen = RaceResultScreen(
            results,
            self_user_id=self_user_id,
            reason=reason,
            on_exit=(lambda: page.run_task(exit_race)) if on_exit is not None else None,
        )
        page.title = screen.title
        body.content = screen.build()

    async def exit_race(_: ft.ControlEvent | None = None) -> None:
        nonlocal exit_requested
        exit_requested = True
        if connection is not None:
            await connection.close()
        if on_exit is not None:
            await on_exit()

    async def connect_and_listen() -> None:
        nonlocal connection, target, input_value, race_started, self_user_id, players_state
        websocket_url = api_url.replace("https://", "wss://", 1).replace("http://", "ws://", 1)
        websocket_url += f"/api/v1/rooms/{room_id}/ws"
        retry = 0
        while retry < 5 and not exit_requested:
            try:
                connection = await MultiplayerConnection.open(websocket_url, access_token)
                status.value = "Conectado · sincronizando estado da sala"
                page.update()
                while True:
                    event = await connection.receive()
                    event_type = event.get("type")
                    focus_input = False
                    if event_type == "snapshot":
                        retry = 0
                        target = event.get("text", "")
                        self_user_id = event.get("self_user_id")
                        input_value = event.get("self_typed_text", "")
                        input_field.value = input_value
                        input_field.max_length = len(target)
                        race_started = event.get("phase") == "in_game"
                        input_field.disabled = not race_started
                        countdown.value = {
                            "waiting_for_players": "Aguardando jogadores",
                            "countdown": "A contagem vai começar",
                            "in_game": "Corrida em andamento",
                            "completed": "Partida concluída",
                        }.get(event.get("phase"), "Reconectado")
                        players_state = {
                            player["user_id"]: player for player in event.get("players", [])
                        }
                        render_players(
                            [
                                {**player, "self": player.get("user_id") == self_user_id}
                                for player in players_state.values()
                            ]
                        )
                        render_target(input_value)
                        if race_started and event.get("remaining_seconds") is not None:
                            start_clock(event["remaining_seconds"])
                        if event.get("phase") == "completed" and event.get("results"):
                            show_results(event["results"], None)
                    elif event_type == "countdown":
                        remaining = int(event.get("remaining", 0))
                        countdown.value = "Largada!" if remaining == 0 else f"Começa em {remaining}"
                    elif event_type == "race_started":
                        race_started = True
                        input_field.disabled = False
                        countdown.value = "Digite!"
                        focus_input = True
                        start_clock(float(event.get("time_limit") or 0))
                    elif event_type == "player_progress":
                        known = players_state.get(event["user_id"], {})
                        players_state[event["user_id"]] = {
                            "user_id": event["user_id"],
                            "name": event.get("name") or known.get("name"),
                            "progress": event.get("progress", 0),
                            "completed": event.get("completed", False),
                        }
                        render_players(
                            [
                                {**item, "self": item["user_id"] == self_user_id}
                                for item in players_state.values()
                            ]
                        )
                    elif event_type == "player_disconnected":
                        who = _player_name(players_state.get(event["user_id"], event))
                        status.value = f"{who} desconectou · aguardando reconexão"
                    elif event_type == "player_connected":
                        status.value = "Jogadores conectados à sala"
                    elif event_type == "match_completed":
                        countdown.value = "Corrida encerrada"
                        show_results(event.get("results") or [], event.get("reason"))
                    elif event_type == "input_rejected":
                        message = rejection_message(event.get("reason"))
                        if message is not None:
                            status.value = message
                    page.update()
                    if focus_input:
                        await input_field.focus()
            except Exception:
                if exit_requested:
                    break
                retry += 1
                connection = None
                status.value = f"Conexão interrompida · tentando reconectar ({retry}/5)"
                countdown.value = "Reconectando…"
                input_field.disabled = True
                page.update()
                await asyncio.sleep(min(2**retry, 8))
        if not exit_requested:
            status.value = "Não foi possível reconectar. Volte à sala e abra a partida novamente."
            countdown.value = "Sem conexão"
            input_field.disabled = True
            page.update()

    race_screen = ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=20,
        controls=[
            ft.ResponsiveRow(
                columns=12,
                spacing=12,
                run_spacing=10,
                controls=[
                    ft.Container(
                        col={
                            ft.ResponsiveRowBreakpoint.XS: 12,
                            ft.ResponsiveRowBreakpoint.MD: 7,
                        },
                        content=ft.Column(
                            spacing=4,
                            controls=[
                                ft.Text(
                                    "TYPERUSH · PARTIDA",
                                    color=CYAN,
                                    size=12,
                                    weight=ft.FontWeight.BOLD,
                                ),
                                ft.Text(
                                    "Corrida ao vivo",
                                    color=TEXT,
                                    size=28,
                                    weight=ft.FontWeight.BOLD,
                                ),
                            ],
                        ),
                    ),
                    ft.Container(
                        col={
                            ft.ResponsiveRowBreakpoint.XS: 12,
                            ft.ResponsiveRowBreakpoint.MD: 5,
                        },
                        alignment=ft.Alignment(1, 0),
                        content=ft.Row(
                            alignment=ft.MainAxisAlignment.END,
                            controls=[
                                countdown,
                                ft.Container(
                                    padding=ft.Padding.symmetric(horizontal=12, vertical=4),
                                    border_radius=10,
                                    bgcolor=CARD,
                                    border=ft.Border.all(1, "#20222B"),
                                    content=ft.Row(
                                        spacing=6,
                                        tight=True,
                                        controls=[
                                            ft.Icon(ft.Icons.TIMER_OUTLINED, color=MUTED, size=18),
                                            clock,
                                        ],
                                    ),
                                ),
                                ft.Button(
                                    content=ft.Text("← Voltar às salas", color=TEXT),
                                    on_click=exit_race,
                                    bgcolor=CARD,
                                    visible=on_exit is not None,
                                ),
                            ],
                        ),
                    ),
                ],
            ),
            ft.Container(
                padding=ft.Padding.symmetric(horizontal=28, vertical=24),
                border=ft.Border.all(1, "#20222B"),
                border_radius=20,
                bgcolor=CARD,
                content=ft.Column(
                    spacing=18,
                    controls=[
                        target_view,
                        ft.ResponsiveRow(
                            columns=12,
                            controls=[ft.Container(col=12, content=input_field)],
                        ),
                        status,
                    ],
                ),
            ),
            ft.Container(
                padding=ft.Padding.symmetric(horizontal=20, vertical=18),
                border=ft.Border.all(1, "#20222B"),
                border_radius=18,
                bgcolor=CARD,
                content=ft.Column(
                    spacing=12,
                    controls=[
                        ft.Text(
                            "PROGRESSO DOS JOGADORES",
                            color=MUTED,
                            size=12,
                            weight=ft.FontWeight.BOLD,
                        ),
                        progress_list,
                    ],
                ),
            ),
        ],
    )
    body.content = race_screen
    if screen_host is not None:
        screen_host.content = body
    else:
        page.add(body)
    page.update()
    page.run_task(connect_and_listen)


def _player_name(player: dict[str, Any]) -> str:
    """Nome de exibição do adversário (ou um apelido curto se o servidor não mandou)."""
    return player.get("name") or f"Jogador {str(player.get('user_id', ''))[:8]}"
