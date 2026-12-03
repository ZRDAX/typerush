from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from typing import Any
from uuid import UUID

import flet as ft

from desktop.app.api_config import API_URL
from desktop.app.dashboard import build_navigation_sidebar, build_profile_chip
from desktop.app.multiplayer import build_multiplayer_race
from desktop.app.room import RoomScreen
from desktop.app.screen import Navigation
from desktop.app.services.rooms import RoomsApi
from desktop.app.widgets import segmented
from typerush_core.generator import DIFFICULTY_LABELS, TEXT_MODE_LABELS

BACKGROUND = "#0B0D12"
CARD = "#13151C"
CARD_SOFT = "#101116"
TEXT = "#F2F3F7"
MUTED = "#898D9A"
VIOLET = "#9471FF"
CYAN = "#42CAD4"
GREEN = "#49D597"
FAINT = "#555967"
# Relógio da partida rápida parado: o "PRONTO" já aparece no selo ao lado.
IDLE_TIMER = "00:00"
ROOM_NAME_MAX = 60
INVITE_CODE_LENGTH = 8
COMPACT_LOBBY_WIDTH = 700
_FIELD_STYLE: dict[str, Any] = {
    "border_color": "#343743",
    "focused_border_color": CYAN,
    "cursor_color": CYAN,
    "bgcolor": "#191B20",
    "text_size": 11,
    "height": 36,
    "border_radius": 6,
    "content_padding": ft.Padding.symmetric(horizontal=11, vertical=8),
}


def build_rooms_screen(
    page: ft.Page,
    screen_host: ft.Container,
    access_token: str,
    profile: dict[str, Any],
    *,
    on_back: Callable[[], None],
    on_practice: Callable[[], None] | None = None,
    on_settings: Callable[[], None] | None = None,
    on_ranking: Callable[[], None] | None = None,
    on_profile: Callable[[], None] | None = None,
) -> ft.Row:
    page.padding = 0
    api = RoomsApi(access_token, API_URL)
    rooms_list = ft.Column(spacing=10)
    public_rooms: list[dict[str, Any]] = []
    status = ft.Text("Carregando salas…", size=11, color=MUTED)
    status.size = 9
    room_message = ""
    matchmaking_status = ft.Text("Partida rápida · 2 jogadores · português", size=10, color=MUTED)
    matchmaking_timer = ft.Text(
        IDLE_TIMER,
        size=34,
        color=FAINT,
        weight=ft.FontWeight.BOLD,
        font_family="JetBrains Mono",
    )
    matchmaking_progress = ft.ProgressBar(
        value=None, visible=False, color=VIOLET, bgcolor="#322E43", bar_height=4
    )
    matchmaking_button = ft.Button(
        content=ft.Text("Buscar partida", color=TEXT),
        icon=ft.Icons.SEARCH,
        bgcolor=VIOLET,
        color=TEXT,
    )
    room_name = ft.TextField(
        value="Corrida dos amigos",
        on_change=lambda event: _limit(event.control, ROOM_NAME_MAX),
        **_FIELD_STYLE,
    )
    invite_code = ft.TextField(
        hint_text="Código de convite",
        expand=True,
        capitalization=ft.TextCapitalization.CHARACTERS,
        on_change=lambda event: _limit(event.control, INVITE_CODE_LENGTH, upper=True),
        **_FIELD_STYLE,
    )
    room_search = ft.TextField(
        hint_text="Buscar salas",
        prefix_icon=ft.Icons.SEARCH,
        width=190,
        height=34,
        text_size=10,
        border_color="#252833",
        focused_border_color=VIOLET,
        content_padding=ft.Padding.symmetric(horizontal=10, vertical=5),
    )
    initial_width = float(page.width or page.window.width or 1440)
    room_search.width = _search_width(initial_width)
    # Escolhas do formulário "Criar sala" (seletores segmentados, como na tela da sala).
    new_room: dict[str, str] = {"visibility": "private", "players": "4", "difficulty": "medium"}
    private_form = ft.Container(visible=False)
    private_form_arrow = ft.Icon(ft.Icons.EXPAND_MORE, size=16, color=MUTED)
    current_room: dict[str, Any] | None = None
    room_open = False
    poll_in_progress = False
    matchmaking_active = False
    matchmaking_polling = False
    matchmaking_started_at: float | None = None

    async def cancel_matchmaking(*, quiet: bool = False) -> None:
        nonlocal matchmaking_active, matchmaking_started_at
        if not matchmaking_active:
            return
        matchmaking_active = False
        matchmaking_started_at = None
        matchmaking_button.content = ft.Text("Buscar partida", color=TEXT)
        matchmaking_button.icon = ft.Icons.SEARCH
        matchmaking_button.bgcolor = VIOLET
        matchmaking_progress.visible = False
        matchmaking_timer.value = IDLE_TIMER
        matchmaking_timer.color = FAINT
        try:
            await api.request("DELETE", "/matchmaking/queue")
        except RuntimeError as error:
            if not quiet:
                matchmaking_status.value = str(error)
                matchmaking_status.color = "#F29A9A"
        else:
            if not quiet:
                matchmaking_status.value = "Busca cancelada."
                matchmaking_status.color = MUTED
        page.update()

    async def poll_matchmaking() -> None:
        nonlocal matchmaking_polling, matchmaking_active
        matchmaking_polling = True
        try:
            while matchmaking_active:
                await asyncio.sleep(2)
                if not matchmaking_active:
                    return
                try:
                    queue = await api.request("GET", "/matchmaking/queue/me")
                except RuntimeError as error:
                    if matchmaking_active:
                        matchmaking_status.value = str(error)
                        matchmaking_status.color = "#F29A9A"
                        page.update()
                    return
                if not matchmaking_active:
                    return
                if queue.get("status") == "matched" and queue.get("room_id"):
                    matchmaking_active = False
                    matchmaking_progress.visible = False
                    matchmaking_status.value = "Partida encontrada. Entrando na sala…"
                    matchmaking_status.color = CYAN
                    matchmaking_button.disabled = True
                    page.update()
                    await join_room(None, str(queue["room_id"]), None)
                    return
                elapsed = (
                    int(time.monotonic() - matchmaking_started_at)
                    if matchmaking_started_at is not None
                    else 0
                )
                minutes, seconds = divmod(elapsed, 60)
                matchmaking_status.value = (
                    f"Procurando jogadores · {minutes:02d}:{seconds:02d} · precisa de 2 jogadores"
                )
                matchmaking_timer.value = f"{minutes:02d}:{seconds:02d}"
                matchmaking_status.color = CYAN
                page.update()
        finally:
            matchmaking_polling = False

    async def toggle_matchmaking(_: ft.ControlEvent | None = None) -> None:
        nonlocal matchmaking_active, matchmaking_started_at
        if matchmaking_active:
            await cancel_matchmaking()
            return
        try:
            queue = await api.request(
                "POST",
                "/matchmaking/queue",
                payload={"preferred_players": 2, "language": "pt-BR"},
            )
        except RuntimeError as error:
            matchmaking_progress.visible = False
            matchmaking_status.value = str(error)
            matchmaking_status.color = "#F29A9A"
            page.update()
            return
        if queue.get("status") == "matched" and queue.get("room_id"):
            await join_room(None, str(queue["room_id"]), None)
            return
        matchmaking_active = True
        matchmaking_started_at = time.monotonic()
        matchmaking_progress.visible = True
        matchmaking_button.content = ft.Text("Cancelar busca", color=TEXT)
        matchmaking_button.icon = ft.Icons.CLOSE
        matchmaking_button.bgcolor = "#353142"
        matchmaking_status.value = "Procurando jogadores · 00:00 · precisa de 2 jogadores"
        matchmaking_timer.value = "00:00"
        matchmaking_timer.color = TEXT
        matchmaking_status.color = CYAN
        page.update()
        if not matchmaking_polling:
            page.run_task(poll_matchmaking)

    async def refresh_rooms() -> None:
        nonlocal public_rooms
        status.value = "Atualizando salas…"
        status.color = MUTED
        page.update()
        try:
            rooms = await api.request("GET", "/rooms")
        except RuntimeError as error:
            public_rooms = []
            rooms_list.controls = []
            status.value = str(error)
            status.color = "#F29A9A"
        else:
            public_rooms = rooms
            render_rooms()
            status.color = MUTED
        page.update()

    def compact_lobby() -> bool:
        """Tela estreita: a coluna STATUS sai (toda sala listada está aguardando)."""
        return float(page.width or page.window.width or 1440) < COMPACT_LOBBY_WIDTH

    def room_card(room: dict[str, Any]) -> ft.Container:
        occupied = int(room.get("member_count", 0))
        capacity = int(room.get("max_players", 0))
        player_dots = ft.Row(
            spacing=3,
            controls=[
                ft.Container(
                    width=14,
                    height=14,
                    border_radius=50,
                    bgcolor=color if index < occupied else "#252833",
                )
                for index, color in enumerate(("#7657BA", "#654136", "#405D4A", "#59502F"))
            ],
        )
        return ft.Container(
            padding=ft.Padding.symmetric(horizontal=12, vertical=10),
            border_radius=8,
            bgcolor=CARD_SOFT,
            # Sem wrap: no Flutter uma linha com wrap não aceita filhos com expand.
            content=ft.Row(
                spacing=9,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(
                        expand=4,
                        content=ft.Column(
                            spacing=3,
                            controls=[
                                ft.Text(
                                    room["name"],
                                    color=TEXT,
                                    size=11,
                                    weight=ft.FontWeight.BOLD,
                                ),
                                ft.Text(
                                    f"Anfitrião @{room.get('host_username') or 'jogador'}"
                                    f" · {_text_mode_label(room)}",
                                    color=MUTED,
                                    size=8,
                                ),
                            ],
                        ),
                    ),
                    ft.Container(
                        expand=3,
                        content=ft.Row(
                            spacing=7,
                            controls=[
                                player_dots,
                                ft.Text(f"{occupied}/{capacity}", size=9, color=TEXT),
                            ],
                        ),
                    ),
                    ft.Container(
                        expand=2,
                        content=ft.Text(
                            _difficulty_label(room),
                            size=9,
                            color=MUTED,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    ),
                    ft.Container(
                        expand=2,
                        visible=not compact_lobby(),
                        content=ft.Text("Aguardando", size=9, color=GREEN),
                    ),
                    ft.Button(
                        content=ft.Text("Entrar", color=TEXT, size=9),
                        on_click=lambda _, item=room: page.run_task(
                            join_room, None, item["id"], None
                        ),
                        bgcolor="#20232C",
                        color=TEXT,
                        height=30,
                    ),
                ],
            ),
        )

    def render_rooms() -> None:
        query = (room_search.value or "").strip().casefold()
        visible_rooms = [
            room for room in public_rooms if query in str(room.get("name", "")).casefold()
        ]
        status.value = (
            f"{len(visible_rooms)} / {len(public_rooms)} salas"
            if query
            else f"{len(public_rooms)} salas"
        )
        if visible_rooms:
            rooms_list.controls = [room_card(room) for room in visible_rooms]
        else:
            rooms_list.controls = [
                ft.Container(
                    height=220,
                    alignment=ft.Alignment(0, 0),
                    padding=ft.Padding.symmetric(horizontal=20, vertical=48),
                    content=ft.Column(
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=10,
                        controls=[
                            ft.Icon(ft.Icons.GROUPS_OUTLINED, size=30, color="#777C8A"),
                            ft.Text(
                                "Nenhuma sala encontrada"
                                if query
                                else "Nenhuma sala aberta no momento",
                                size=14,
                                color=TEXT,
                                text_align=ft.TextAlign.CENTER,
                            ),
                            ft.Text(
                                "Tente outro nome de sala."
                                if query
                                else "Busque uma partida rápida ou crie uma sala para seus amigos.",
                                size=10,
                                color=MUTED,
                                text_align=ft.TextAlign.CENTER,
                            ),
                        ],
                    ),
                )
            ]
        page.update()

    room_search.on_change = lambda _: render_rooms()

    async def create_room(_: ft.ControlEvent) -> None:
        if matchmaking_active:
            await cancel_matchmaking(quiet=True)
        name = (room_name.value or "").strip()
        if not name:
            status.value = "Digite um nome para a sala."
            status.color = "#F29A9A"
            page.update()
            return
        try:
            room = await api.request(
                "POST",
                "/rooms",
                payload={
                    "name": name,
                    "is_private": new_room["visibility"] == "private",
                    "max_players": int(new_room["players"]),
                    "difficulty": new_room["difficulty"],
                },
            )
        except RuntimeError as error:
            status.value = str(error)
            status.color = "#F29A9A"
            page.update()
            return
        await open_room(room)

    def toggle_private_form(_: ft.ControlEvent | None = None) -> None:
        private_form.visible = not private_form.visible
        private_form_arrow.icon = (
            ft.Icons.EXPAND_LESS if private_form.visible else ft.Icons.EXPAND_MORE
        )
        page.update()

    async def join_room(
        _: ft.ControlEvent | None = None,
        room_id: str | None = None,
        code: str | None = None,
    ) -> None:
        if matchmaking_active:
            await cancel_matchmaking(quiet=True)
        if room_id is None and code is None:
            code = (invite_code.value or "").strip().upper()
            if len(code) != 8:
                status.value = "Digite um código de sala com 8 caracteres."
                status.color = "#F29A9A"
                page.update()
                return
        try:
            room = await api.request(
                "POST",
                "/rooms/join",
                payload={"room_id": room_id, "code": code},
            )
        except RuntimeError as error:
            status.value = str(error)
            status.color = "#F29A9A"
            page.update()
            return
        invite_code.value = ""
        await open_room(room)

    async def close_current_room() -> None:
        """Sai da sala atual (o anfitrião fecha a sala) sem mudar de tela."""
        nonlocal room_open, current_room
        if current_room is None:
            return
        room = current_room
        room_open = False
        current_room = None
        try:
            if room["host_user_id"] == profile["id"]:
                await api.request("DELETE", f"/rooms/{room['id']}")
            else:
                await api.request("POST", f"/rooms/{room['id']}/leave")
        except RuntimeError:
            pass

    async def leave_room() -> None:
        if current_room is None:
            return
        await close_current_room()
        await return_to_lobby()

    async def exit_lobby() -> None:
        if matchmaking_active:
            await cancel_matchmaking(quiet=True)
        await close_current_room()
        page.on_resized = None
        on_back()

    def leave_then(callback: Callable[[], None] | None) -> Callable[[], None] | None:
        """Ação do menu lateral dentro da sala: sai da sala e depois navega."""
        if callback is None:
            return None

        async def go() -> None:
            await close_current_room()
            page.on_resized = None
            callback()

        return lambda: page.run_task(go)

    def show_room_error(error: RuntimeError) -> None:
        nonlocal room_message
        room_message = str(error)
        if current_room is not None:
            render_room(current_room)
        page.update()

    async def set_ready(is_ready: bool) -> None:
        if current_room is None:
            return
        try:
            room = await api.request(
                "POST",
                f"/rooms/{current_room['id']}/ready",
                payload={"is_ready": is_ready},
            )
        except RuntimeError as error:
            show_room_error(error)
            return
        await open_room(room, keep_polling=True)

    async def start_room() -> None:
        if current_room is None:
            return
        try:
            await api.request("POST", f"/rooms/{current_room['id']}/start")
        except RuntimeError as error:
            show_room_error(error)

    async def update_room_settings(changes: dict[str, Any]) -> None:
        if current_room is None:
            return
        try:
            room = await api.request(
                "PATCH", f"/rooms/{current_room['id']}/settings", payload=changes
            )
        except RuntimeError as error:
            show_room_error(error)
            return
        await open_room(room, keep_polling=True)

    async def copy_room_code(code: str) -> None:
        nonlocal room_message
        try:
            await ft.Clipboard().set(code)
        except Exception:  # noqa: BLE001 - área de transferência indisponível
            room_message = f"Não deu para copiar. O código é {code}."
        else:
            room_message = ""
            page.show_dialog(ft.SnackBar(ft.Text(f"Código {code} copiado.")))
        if current_room is not None:
            render_room(current_room)
        page.update()

    async def open_room(room: dict[str, Any], *, keep_polling: bool = False) -> None:
        nonlocal current_room, room_open, room_message
        current_room = room
        room_open = True
        room_message = ""
        page.on_resized = None
        render_room(room)
        page.update()
        if not keep_polling and not poll_in_progress:
            page.run_task(poll_room)

    def render_room(room: dict[str, Any]) -> None:
        navigation = Navigation(
            on_home=leave_then(on_back),
            on_practice=leave_then(on_practice),
            on_rooms=lambda: page.run_task(leave_room),
            on_ranking=leave_then(on_ranking),
            on_profile=leave_then(on_profile),
            on_settings=leave_then(on_settings),
        )
        RoomScreen(
            profile,
            navigation,
            room=room,
            message=room_message,
            on_ready=lambda value: page.run_task(set_ready, value),
            on_start=lambda: page.run_task(start_room),
            on_leave=lambda: page.run_task(leave_room),
            on_settings=lambda changes: page.run_task(update_room_settings, changes),
            on_copy_code=lambda code: page.run_task(copy_room_code, code),
        ).show(page, screen_host)

    async def poll_room() -> None:
        nonlocal poll_in_progress, room_open, current_room, room_message
        poll_in_progress = True
        try:
            while room_open:
                if current_room is None:
                    return
                room_id = current_room["id"]
                await asyncio.sleep(2)
                if not room_open or current_room is None or current_room["id"] != room_id:
                    return
                try:
                    room = await api.request("GET", f"/rooms/{room_id}")
                except RuntimeError as error:
                    if not room_open or current_room is None or current_room["id"] != room_id:
                        return
                    room_message = str(error)
                    render_room(current_room)
                    try:
                        page.update()
                    except RuntimeError:
                        return
                    continue
                if not room_open or current_room is None or current_room["id"] != room_id:
                    return
                if room["status"] in {"starting", "in_game"}:
                    room_open = False
                    await open_race(room)
                    return
                current_room = room
                render_room(room)
                try:
                    page.update()
                except RuntimeError:
                    return
        finally:
            poll_in_progress = False

    async def open_race(room: dict[str, Any]) -> None:
        async def race_exit() -> None:
            nonlocal current_room
            current_room = room
            await leave_room()

        await build_multiplayer_race(
            page,
            UUID(room["id"]),
            access_token,
            screen_host=screen_host,
            on_exit=race_exit,
        )

    async def return_to_lobby() -> None:
        screen_host.content = build_rooms_screen(
            page,
            screen_host,
            access_token,
            profile,
            on_back=on_back,
            on_practice=on_practice,
            on_settings=on_settings,
            on_ranking=on_ranking,
            on_profile=on_profile,
        )
        page.title = "TypeRush · Salas"
        page.update()

    matchmaking_button.on_click = toggle_matchmaking
    matchmaking_button.height = 38
    matchmaking_button.expand = True

    def choose_new_room(key: str) -> Callable[[str], None]:
        def choose(value: str) -> None:
            new_room[key] = value
            render_private_form()
            page.update()

        return choose

    def render_private_form() -> None:
        private_form.content = ft.Column(
            spacing=12,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                _form_field("Nome da sala", room_name),
                _form_field(
                    "Visibilidade",
                    segmented(
                        {"private": "Privada", "public": "Pública"},
                        new_room["visibility"],
                        choose_new_room("visibility"),
                    ),
                ),
                _form_field(
                    "Jogadores",
                    segmented(
                        {str(size): str(size) for size in (2, 4, 6, 8)},
                        new_room["players"],
                        choose_new_room("players"),
                    ),
                ),
                _form_field(
                    "Nível do texto",
                    segmented(
                        DIFFICULTY_LABELS, new_room["difficulty"], choose_new_room("difficulty")
                    ),
                ),
                ft.Row(
                    spacing=8,
                    controls=[
                        ft.Button(
                            content=ft.Text("Cancelar", size=10, color=TEXT),
                            on_click=toggle_private_form,
                            bgcolor="#252832",
                            height=34,
                            expand=True,
                        ),
                        ft.Button(
                            content=ft.Text(
                                "Criar sala", size=10, color=TEXT, weight=ft.FontWeight.BOLD
                            ),
                            on_click=create_room,
                            bgcolor=VIOLET,
                            height=34,
                            expand=True,
                        ),
                    ],
                ),
            ],
        )

    render_private_form()
    private_form.visible = False

    status_header = ft.Container(
        expand=2,
        visible=not compact_lobby(),
        content=ft.Text("STATUS", size=8, color=MUTED),
    )

    def lobby_panel_height() -> float | None:
        viewport_width = float(page.width or page.window.width or 1440)
        if viewport_width < 1200:
            return None
        return max(440, float(page.height or page.window.height or 780) - 125)

    screen = ft.Column(
        expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        scroll=ft.ScrollMode.AUTO,
        spacing=18,
        controls=[
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                wrap=True,
                controls=[
                    ft.Column(
                        spacing=1,
                        controls=[
                            ft.Text("MULTIPLAYER", size=8, color=CYAN),
                            ft.Text("Salas", size=18, color=TEXT, weight=ft.FontWeight.BOLD),
                        ],
                    ),
                    ft.Row(
                        spacing=10,
                        controls=[room_search, build_profile_chip(profile)],
                    ),
                ],
            ),
            ft.ResponsiveRow(
                height=lobby_panel_height(),
                columns=12,
                spacing=12,
                run_spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=[
                    ft.Container(
                        col={
                            ft.ResponsiveRowBreakpoint.XS: 12,
                            ft.ResponsiveRowBreakpoint.MD: 4,
                            ft.ResponsiveRowBreakpoint.LG: 3,
                        },
                        content=ft.Column(
                            spacing=10,
                            controls=[
                                ft.Container(
                                    padding=18,
                                    border_radius=12,
                                    border=ft.Border.all(1, "#332B4C"),
                                    bgcolor="#191623",
                                    content=ft.Column(
                                        spacing=9,
                                        controls=[
                                            ft.Row(
                                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                                controls=[
                                                    ft.Text(
                                                        "PARTIDA RÁPIDA",
                                                        size=8,
                                                        color=CYAN,
                                                        weight=ft.FontWeight.BOLD,
                                                    ),
                                                    ft.Row(
                                                        spacing=4,
                                                        controls=[
                                                            ft.Container(
                                                                width=6,
                                                                height=6,
                                                                border_radius=50,
                                                                bgcolor=GREEN,
                                                            ),
                                                            ft.Text("PRONTO", size=8, color=MUTED),
                                                        ],
                                                    ),
                                                ],
                                            ),
                                            ft.Text(
                                                "Tempo de busca",
                                                size=9,
                                                color=MUTED,
                                            ),
                                            matchmaking_timer,
                                            matchmaking_status,
                                            matchmaking_progress,
                                            ft.Row(controls=[matchmaking_button]),
                                        ],
                                    ),
                                ),
                                ft.Container(
                                    padding=ft.Padding.symmetric(horizontal=13, vertical=11),
                                    border_radius=11,
                                    bgcolor=CARD,
                                    border=ft.Border.all(1, "#20232C"),
                                    content=ft.Column(
                                        spacing=10,
                                        controls=[
                                            ft.Container(
                                                on_click=toggle_private_form,
                                                content=ft.Row(
                                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                                    controls=[
                                                        ft.Row(
                                                            spacing=9,
                                                            controls=[
                                                                ft.Icon(
                                                                    ft.Icons.LOCK_OUTLINE,
                                                                    size=16,
                                                                    color=VIOLET,
                                                                ),
                                                                ft.Text(
                                                                    "Criar sala",
                                                                    size=10,
                                                                    color=TEXT,
                                                                    weight=ft.FontWeight.BOLD,
                                                                ),
                                                            ],
                                                        ),
                                                        private_form_arrow,
                                                    ],
                                                ),
                                            ),
                                            private_form,
                                        ],
                                    ),
                                ),
                                ft.Container(
                                    padding=13,
                                    border_radius=11,
                                    bgcolor=CARD,
                                    border=ft.Border.all(1, "#20232C"),
                                    content=ft.Column(
                                        spacing=9,
                                        controls=[
                                            ft.Text(
                                                "Entrar com código",
                                                size=10,
                                                color=TEXT,
                                                weight=ft.FontWeight.BOLD,
                                            ),
                                            ft.Row(
                                                spacing=7,
                                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                                controls=[
                                                    invite_code,
                                                    ft.Button(
                                                        content=ft.Text(
                                                            "Entrar", size=10, color=TEXT
                                                        ),
                                                        on_click=lambda _: page.run_task(join_room),
                                                        bgcolor="#252832",
                                                        height=36,
                                                    ),
                                                ],
                                            ),
                                            ft.Text(
                                                "Digite o código de convite de 8 caracteres.",
                                                size=8,
                                                color=MUTED,
                                            ),
                                        ],
                                    ),
                                ),
                            ],
                        ),
                    ),
                    ft.Container(
                        col={
                            ft.ResponsiveRowBreakpoint.XS: 12,
                            ft.ResponsiveRowBreakpoint.MD: 8,
                            ft.ResponsiveRowBreakpoint.LG: 6,
                        },
                        height=lobby_panel_height(),
                        padding=16,
                        border_radius=12,
                        bgcolor=CARD,
                        border=ft.Border.all(1, "#20232C"),
                        content=ft.Column(
                            expand=True,
                            spacing=10,
                            controls=[
                                ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    controls=[
                                        ft.Row(
                                            spacing=9,
                                            controls=[
                                                ft.Text(
                                                    "Salas abertas",
                                                    size=14,
                                                    color=TEXT,
                                                    weight=ft.FontWeight.BOLD,
                                                ),
                                                status,
                                            ],
                                        ),
                                        ft.IconButton(
                                            icon=ft.Icons.REFRESH,
                                            tooltip="Atualizar salas",
                                            on_click=lambda _: page.run_task(refresh_rooms),
                                        ),
                                    ],
                                ),
                                ft.Container(height=1, bgcolor="#252832"),
                                ft.Row(
                                    spacing=9,
                                    controls=[
                                        ft.Container(
                                            expand=4,
                                            content=ft.Text("SALA", size=8, color=MUTED),
                                        ),
                                        ft.Container(
                                            expand=3,
                                            content=ft.Text("JOGADORES", size=8, color=MUTED),
                                        ),
                                        ft.Container(
                                            expand=2,
                                            content=ft.Text("NÍVEL", size=8, color=MUTED),
                                        ),
                                        status_header,
                                        ft.Container(width=58),
                                    ],
                                ),
                                ft.Container(height=1, bgcolor="#252832"),
                                ft.Container(expand=True, content=rooms_list),
                            ],
                        ),
                    ),
                    ft.Container(
                        col={
                            ft.ResponsiveRowBreakpoint.XS: 12,
                            ft.ResponsiveRowBreakpoint.MD: 12,
                            ft.ResponsiveRowBreakpoint.LG: 3,
                        },
                        height=lobby_panel_height(),
                        padding=15,
                        border_radius=12,
                        bgcolor=CARD,
                        border=ft.Border.all(1, "#20232C"),
                        content=ft.Column(
                            expand=True,
                            spacing=13,
                            controls=[
                                ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    controls=[
                                        ft.Text(
                                            "Jogar com amigos",
                                            size=14,
                                            color=TEXT,
                                            weight=ft.FontWeight.BOLD,
                                        ),
                                    ],
                                ),
                                ft.Container(height=1, bgcolor="#252832"),
                                ft.Container(
                                    expand=True,
                                    alignment=ft.Alignment(0, -0.75),
                                    content=ft.Column(
                                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                        spacing=9,
                                        controls=[
                                            ft.Icon(
                                                ft.Icons.GROUPS_OUTLINED,
                                                size=26,
                                                color="#777C8A",
                                            ),
                                            ft.Text(
                                                "Convide seus amigos",
                                                size=11,
                                                color=TEXT,
                                                text_align=ft.TextAlign.CENTER,
                                            ),
                                            ft.Text(
                                                "Crie uma sala privada e envie o código.",
                                                size=9,
                                                color=MUTED,
                                                text_align=ft.TextAlign.CENTER,
                                            ),
                                        ],
                                    ),
                                ),
                            ],
                        ),
                    ),
                ],
            ),
        ],
    )

    def update_lobby_responsive_layout(_: ft.ControlEvent | None = None) -> None:
        viewport_width = float(page.width or page.window.width or 1440)
        height = lobby_panel_height()
        lobby_grid = screen.controls[1]
        lobby_grid.height = height
        lobby_grid.controls[1].height = height
        lobby_grid.controls[2].height = height
        room_search.width = _search_width(viewport_width)
        if status_header.visible == compact_lobby():
            status_header.visible = not compact_lobby()
            render_rooms()
        page.update()

    page.on_resized = update_lobby_responsive_layout
    page.run_task(refresh_rooms)
    sidebar = build_navigation_sidebar(
        "race",
        on_home=lambda: page.run_task(exit_lobby),
        on_practice=on_practice,
        on_rooms=lambda: page.run_task(refresh_rooms),
        on_ranking=on_ranking,
        on_profile=on_profile,
        on_settings=on_settings,
    )
    return ft.Row(
        expand=True,
        spacing=0,
        controls=[
            sidebar,
            ft.Container(expand=True, padding=ft.Padding.only(left=20), content=screen),
        ],
    )


def _difficulty_label(room: dict[str, Any]) -> str:
    """Nome do nível escolhido pelo anfitrião (salas antigas são intermediárias)."""
    return DIFFICULTY_LABELS.get(str(room.get("difficulty") or "medium"), "Intermediário")


def _text_mode_label(room: dict[str, Any]) -> str:
    """Frases ou palavras soltas, como o anfitrião escolheu."""
    return TEXT_MODE_LABELS.get(str(room.get("text_mode") or "sentences"), "Frases")


def _limit(field: ft.TextField, size: int, *, upper: bool = False) -> None:
    """Corta o texto no limite (sem o contador "18/60" do ``max_length``)."""
    value = field.value or ""
    limited = (value.upper() if upper else value)[:size]
    if limited != value:
        field.value = limited
        field.update()


def _form_field(label: str, control: ft.Control) -> ft.Column:
    """Rótulo pequeno em cima do campo, no mesmo estilo da tela da sala."""
    return ft.Column(
        spacing=6,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[ft.Text(label, size=9, color=MUTED, weight=ft.FontWeight.BOLD), control],
    )


def _search_width(viewport_width: float) -> int:
    return 160 if viewport_width < 600 else 190
