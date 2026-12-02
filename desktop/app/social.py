from __future__ import annotations

import asyncio
import os
import time
from collections.abc import Callable
from typing import Any
from uuid import UUID

import flet as ft
import httpx

from desktop.app.dashboard import build_navigation_sidebar, build_profile_chip
from desktop.app.multiplayer import build_multiplayer_race

BACKGROUND = "#0B0D12"
CARD = "#13151C"
CARD_SOFT = "#101116"
TEXT = "#F2F3F7"
MUTED = "#898D9A"
VIOLET = "#9471FF"
CYAN = "#42CAD4"
GREEN = "#49D597"
API_URL = os.getenv("TYPERUSH_API_URL", "http://127.0.0.1:8001").rstrip("/")


class RoomsApi:
    def __init__(self, access_token: str, api_url: str = API_URL) -> None:
        self.access_token = access_token
        self.api_url = api_url.rstrip("/")

    async def request(
        self,
        method: str,
        path: str,
        *,
        payload: dict[str, Any] | None = None,
    ) -> Any:
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                response = await client.request(
                    method,
                    f"{self.api_url}/api/v1{path}",
                    headers={"Authorization": f"Bearer {self.access_token}"},
                    json=payload,
                )
        except httpx.RequestError as exc:
            raise RuntimeError("Não foi possível conectar à API TypeRush.") from exc
        if response.is_error:
            try:
                detail = response.json().get("detail")
            except (ValueError, AttributeError):
                detail = None
            messages = {
                "room_full": "A sala está cheia.",
                "room_not_found": "A sala não existe ou não está mais disponível.",
                "room_requires_two_players": "São necessários pelo menos dois jogadores.",
                "players_not_ready": "Todos os jogadores precisam estar prontos.",
                "private_room_requires_code": "Esta sala exige um código de convite.",
                "already_in_active_room": "Você já está em outra sala ativa.",
                "already_in_matchmaking_queue": "Você já está na fila de partidas.",
            }
            if detail in messages:
                raise RuntimeError(messages[detail])
            raise RuntimeError("A operação da sala não foi concluída.")
        if response.status_code == 204 or not response.content:
            return None
        return response.json()


def build_rooms_screen(
    page: ft.Page,
    screen_host: ft.Container,
    access_token: str,
    profile: dict[str, Any],
    *,
    on_back: Callable[[], None],
    on_practice: Callable[[], None] | None = None,
    on_settings: Callable[[], None] | None = None,
) -> ft.Row:
    page.padding = 0
    api = RoomsApi(access_token)
    rooms_list = ft.Column(spacing=10)
    public_rooms: list[dict[str, Any]] = []
    status = ft.Text("Carregando salas…", size=11, color=MUTED)
    status.size = 9
    room_status = ft.Text("", size=11, color=MUTED)
    matchmaking_status = ft.Text("2-player matchmaking · Portuguese", size=10, color=MUTED)
    matchmaking_timer = ft.Text(
        "READY",
        size=38,
        color=TEXT,
        weight=ft.FontWeight.BOLD,
        font_family="JetBrains Mono",
    )
    matchmaking_progress = ft.ProgressBar(
        value=None, visible=False, color=VIOLET, bgcolor="#322E43", bar_height=4
    )
    matchmaking_button = ft.Button(
        content=ft.Text("Take a seat", color=TEXT),
        icon=ft.Icons.SEARCH,
        bgcolor=VIOLET,
        color=TEXT,
    )
    room_name = ft.TextField(
        label="Room name",
        value="Friday Night Sprint",
        max_length=60,
        border_color="#343743",
        focused_border_color=CYAN,
        cursor_color=CYAN,
        text_size=12,
        dense=True,
    )
    invite_code = ft.TextField(
        hint_text="Invite code",
        max_length=8,
        expand=True,
        border_color="#343743",
        focused_border_color=CYAN,
        cursor_color=CYAN,
        text_size=12,
        dense=True,
    )
    room_search = ft.TextField(
        hint_text="Search rooms",
        prefix_icon=ft.Icons.SEARCH,
        width=190,
        height=34,
        text_size=10,
        border_color="#252833",
        focused_border_color=VIOLET,
        content_padding=ft.Padding.symmetric(horizontal=10, vertical=5),
    )
    initial_width = float(page.width or page.window.width or 1440)
    room_search.width = 110 if initial_width < 600 else 190
    private_room = ft.Switch(label="Private room", value=False, active_color=VIOLET)
    player_count = ft.Dropdown(
        label="Players",
        value="4",
        options=[ft.DropdownOption(key=str(size), text=str(size)) for size in (2, 4, 6, 8)],
        width=110,
    )
    private_form = ft.Container(visible=False)
    room_panel = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO)
    current_room: dict[str, Any] | None = None
    room_screen: ft.Column | None = None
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
        matchmaking_button.content = ft.Text("Take a seat", color=TEXT)
        matchmaking_button.icon = ft.Icons.SEARCH
        matchmaking_button.bgcolor = VIOLET
        matchmaking_progress.visible = False
        matchmaking_timer.value = "READY"
        try:
            await api.request("DELETE", "/matchmaking/queue")
        except RuntimeError as error:
            if not quiet:
                matchmaking_status.value = str(error)
                matchmaking_status.color = "#F29A9A"
        else:
            if not quiet:
                matchmaking_status.value = "Search cancelled."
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
                    matchmaking_status.value = "Match found. Joining room…"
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
                    f"Finding players · {minutes:02d}:{seconds:02d} · need 2 players"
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
        matchmaking_button.content = ft.Text("Cancel search", color=TEXT)
        matchmaking_button.icon = ft.Icons.CLOSE
        matchmaking_button.bgcolor = "#353142"
        matchmaking_status.value = "Finding players · 00:00 · need 2 players"
        matchmaking_timer.value = "00:00"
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
            content=ft.Row(
                spacing=9,
                wrap=True,
                run_spacing=8,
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
                                    f"Host {str(room['host_user_id'])[:8]}",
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
                        content=ft.Text("—", size=9, color=MUTED),
                    ),
                    ft.Container(
                        expand=2,
                        content=ft.Text("Waiting", size=9, color=GREEN),
                    ),
                    ft.Button(
                        content=ft.Text("Join", color=TEXT, size=9),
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
            f"{len(visible_rooms)} / {len(public_rooms)} rooms"
            if query
            else f"{len(public_rooms)} rooms"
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
                                "No open rooms match your search"
                                if query
                                else "No open rooms right now",
                                size=14,
                                color=TEXT,
                                text_align=ft.TextAlign.CENTER,
                            ),
                            ft.Text(
                                "Try another room name."
                                if query
                                else "Start a quick match or create a room for your friends.",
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
                    "is_private": private_room.value,
                    "max_players": int(player_count.value or "4"),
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
        if private_form.visible:
            private_room.value = True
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

    async def leave_room() -> None:
        nonlocal room_open, current_room, room_screen
        if current_room is None:
            return
        room_open = False
        room = current_room
        current_room = None
        room_screen = None
        try:
            if room["host_user_id"] == profile["id"]:
                await api.request("DELETE", f"/rooms/{room['id']}")
            else:
                await api.request("POST", f"/rooms/{room['id']}/leave")
        except RuntimeError:
            pass
        await return_to_lobby()

    async def exit_lobby() -> None:
        nonlocal room_open, current_room, room_screen
        if matchmaking_active:
            await cancel_matchmaking(quiet=True)
        if current_room is not None:
            room = current_room
            room_open = False
            current_room = None
            room_screen = None
            try:
                if room["host_user_id"] == profile["id"]:
                    await api.request("DELETE", f"/rooms/{room['id']}")
                else:
                    await api.request("POST", f"/rooms/{room['id']}/leave")
            except RuntimeError:
                pass
        page.on_resized = None
        on_back()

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
            room_status.value = str(error)
            room_status.color = "#F29A9A"
            page.update()
            return
        await open_room(room, keep_polling=True)

    async def start_room() -> None:
        if current_room is None:
            return
        try:
            await api.request("POST", f"/rooms/{current_room['id']}/start")
        except RuntimeError as error:
            room_status.value = str(error)
            room_status.color = "#F29A9A"
            page.update()

    async def open_room(room: dict[str, Any], *, keep_polling: bool = False) -> None:
        nonlocal current_room, room_open, poll_in_progress, room_screen
        current_room = room
        room_open = True
        page.on_resized = None
        room_status.value = ""
        render_room(room)
        if room_screen is None:
            room_screen = ft.Column(
                expand=True,
                scroll=ft.ScrollMode.AUTO,
                spacing=18,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Text("TypeRush_ · PRIVATE ROOM", size=11, color=CYAN),
                            ft.Button(
                                content=ft.Text("← Sair para o lobby", color=TEXT),
                                on_click=lambda _: page.run_task(leave_room),
                                bgcolor=CARD,
                            ),
                        ],
                    ),
                    ft.Container(
                        padding=22,
                        border_radius=16,
                        border=ft.Border.all(1, "#252731"),
                        bgcolor=CARD,
                        content=room_panel,
                    ),
                ],
            )
        screen_host.content = room_screen
        page.title = "TypeRush · Sala"
        page.update()
        if not keep_polling and not poll_in_progress:
            page.run_task(poll_room)

    def render_room(room: dict[str, Any]) -> None:
        is_host = room["host_user_id"] == profile["id"]
        members = room.get("members", [])
        ready = any(member["user_id"] == profile["id"] and member["is_ready"] for member in members)
        member_rows = []
        for index, member in enumerate(members, start=1):
            own = member["user_id"] == profile["id"]
            member_rows.append(
                ft.Container(
                    padding=12,
                    border_radius=9,
                    bgcolor=CARD_SOFT,
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Text(
                                profile.get("username", "Você") if own else f"Jogador {index}",
                                color=TEXT,
                                size=12,
                            ),
                            ft.Text(
                                "Pronto" if member["is_ready"] else "Aguardando",
                                color=CYAN if member["is_ready"] else MUTED,
                                size=10,
                            ),
                        ],
                    ),
                )
            )
        can_start = len(members) >= 2 and all(member["is_ready"] for member in members)
        room_panel.controls = [
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                wrap=True,
                controls=[
                    ft.Column(
                        spacing=4,
                        controls=[
                            ft.Text(room["name"], size=23, color=TEXT, weight=ft.FontWeight.BOLD),
                            ft.Text(
                                f"{room['member_count']}/{room['max_players']} jogadores · "
                                f"{'Privada' if room['is_private'] else 'Pública'}",
                                size=11,
                                color=MUTED,
                            ),
                        ],
                    ),
                    ft.Text(
                        f"Código: {room['code']}" if room.get("code") else "",
                        size=13,
                        color=CYAN,
                        selectable=True,
                    ),
                ],
            ),
            ft.Text("JOGADORES", size=10, color=MUTED),
            ft.Column(spacing=8, controls=member_rows),
            ft.ResponsiveRow(
                columns=12,
                spacing=10,
                run_spacing=8,
                controls=[
                    ft.Container(
                        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 6},
                        content=ft.Button(
                            content=ft.Text(
                                "Cancelar pronto" if ready else "Estou pronto", color=TEXT
                            ),
                            on_click=lambda _: page.run_task(set_ready, not ready),
                            bgcolor=CYAN if ready else VIOLET,
                            color=TEXT,
                        ),
                    ),
                    ft.Container(
                        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 6},
                        content=ft.Button(
                            content=ft.Text("Iniciar corrida", color=TEXT),
                            on_click=lambda _: page.run_task(start_room),
                            disabled=not is_host or not can_start,
                            bgcolor=VIOLET,
                            color=TEXT,
                        ),
                    ),
                ],
            ),
            room_status,
            ft.Button(
                content=ft.Text("Sair da sala", color=TEXT),
                on_click=lambda _: page.run_task(leave_room),
                bgcolor=CARD,
            ),
        ]

    async def poll_room() -> None:
        nonlocal poll_in_progress, room_open, current_room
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
                    room_status.value = str(error)
                    room_status.color = "#F29A9A"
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
        )
        page.title = "TypeRush · Salas"
        page.update()

    matchmaking_button.on_click = toggle_matchmaking
    matchmaking_button.height = 38
    matchmaking_button.expand = True
    private_form.content = ft.Column(
        spacing=10,
        controls=[
            room_name,
            private_room,
            ft.Row(
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.END,
                controls=[player_count, ft.Container(expand=True)],
            ),
            ft.Row(
                spacing=8,
                controls=[
                    ft.Button(
                        content=ft.Text("Cancel", size=10, color=MUTED),
                        on_click=toggle_private_form,
                        bgcolor=CARD_SOFT,
                    ),
                    ft.Button(
                        content=ft.Text("Create room", size=10, color=TEXT),
                        on_click=create_room,
                        bgcolor=VIOLET,
                    ),
                ],
            ),
        ],
    )

    private_form.visible = False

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
                            ft.Text("Lobby", size=18, color=TEXT, weight=ft.FontWeight.BOLD),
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
                                                        "PUBLIC RACE",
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
                                                            ft.Text("READY", size=8, color=MUTED),
                                                        ],
                                                    ),
                                                ],
                                            ),
                                            ft.Text(
                                                "Next race leaves in",
                                                size=10,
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
                                                                    "Create private room",
                                                                    size=10,
                                                                    color=TEXT,
                                                                    weight=ft.FontWeight.BOLD,
                                                                ),
                                                            ],
                                                        ),
                                                        ft.Icon(
                                                            ft.Icons.ARROW_FORWARD,
                                                            size=15,
                                                            color=MUTED,
                                                        ),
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
                                                "Join with a code",
                                                size=10,
                                                color=TEXT,
                                                weight=ft.FontWeight.BOLD,
                                            ),
                                            ft.Row(
                                                spacing=7,
                                                controls=[
                                                    invite_code,
                                                    ft.Button(
                                                        content=ft.Text(
                                                            "Join", size=10, color=TEXT
                                                        ),
                                                        on_click=lambda _: page.run_task(join_room),
                                                        bgcolor="#252832",
                                                    ),
                                                ],
                                            ),
                                            ft.Text(
                                                "Enter the 8-character invite code.",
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
                                                    "Open rooms",
                                                    size=14,
                                                    color=TEXT,
                                                    weight=ft.FontWeight.BOLD,
                                                ),
                                                status,
                                            ],
                                        ),
                                        ft.IconButton(
                                            icon=ft.Icons.REFRESH,
                                            tooltip="Refresh rooms",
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
                                            content=ft.Text("ROOM", size=8, color=MUTED),
                                        ),
                                        ft.Container(
                                            expand=3,
                                            content=ft.Text("PLAYERS", size=8, color=MUTED),
                                        ),
                                        ft.Container(
                                            expand=2,
                                            content=ft.Text("TEXT", size=8, color=MUTED),
                                        ),
                                        ft.Container(
                                            expand=2,
                                            content=ft.Text("STATUS", size=8, color=MUTED),
                                        ),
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
                                            "Friends",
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
                                                "No friends online",
                                                size=11,
                                                color=TEXT,
                                                text_align=ft.TextAlign.CENTER,
                                            ),
                                            ft.Text(
                                                "Create a private room and share its invite code.",
                                                size=9,
                                                color=MUTED,
                                                text_align=ft.TextAlign.CENTER,
                                            ),
                                        ],
                                    ),
                                ),
                                ft.Button(
                                    content=ft.Text("Copy invite link", size=10, color=TEXT),
                                    icon=ft.Icons.LINK,
                                    disabled=True,
                                    bgcolor="#252832",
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
        room_search.width = 110 if viewport_width < 600 else 190
        page.update()

    page.on_resized = update_lobby_responsive_layout
    page.run_task(refresh_rooms)
    sidebar = build_navigation_sidebar(
        "race",
        on_home=lambda: page.run_task(exit_lobby),
        on_practice=on_practice,
        on_rooms=lambda: page.run_task(refresh_rooms),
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
