from __future__ import annotations

import struct
import zlib
from collections.abc import Callable
from datetime import date, datetime
from typing import Any

import flet as ft

BACKGROUND = "#0B0D12"
SURFACE = "#11131A"
CARD = "#151720"
TEXT = "#F2F3F7"
MUTED = "#898D9A"
FAINT = "#626674"
VIOLET = "#9471FF"
CYAN = "#42CAD4"
GREEN = "#69D4A3"
BORDER = "#252833"


def build_navigation_sidebar(
    active: str,
    *,
    on_home: Callable[[], None] | None = None,
    on_practice: Callable[[], None] | None = None,
    on_rooms: Callable[[], None] | None = None,
    on_ranking: Callable[[], None] | None = None,
    on_profile: Callable[[], None] | None = None,
    on_settings: Callable[[], None] | None = None,
) -> ft.Container:
    """Menu lateral. ``active`` é a chave da tela atual: home, practice, race,
    ranking, profile ou settings."""

    def item(
        key: str,
        label: str,
        icon: str,
        action: Callable[[], None] | None,
        *,
        available: bool = True,
    ) -> ft.Container:
        selected = active == key
        color = TEXT if selected else MUTED if available else FAINT
        return ft.Container(
            width=62,
            padding=ft.Padding.symmetric(vertical=9, horizontal=4),
            border_radius=11,
            bgcolor="#242032" if selected else None,
            tooltip=label if available else f"{label} · em breve",
            ink=available and action is not None,
            on_click=(lambda _: action()) if available and action else None,
            content=ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=5,
                controls=[
                    ft.Icon(icon, color=VIOLET if selected else color, size=19),
                    ft.Text(label, size=8, color=color, text_align=ft.TextAlign.CENTER),
                ],
            ),
        )

    return ft.Container(
        width=58,
        bgcolor=BACKGROUND,
        border=ft.Border.only(right=ft.BorderSide(1, BORDER)),
        padding=ft.Padding.symmetric(vertical=10, horizontal=4),
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=7,
            controls=[
                ft.Container(
                    width=42,
                    height=42,
                    border_radius=12,
                    bgcolor=VIOLET,
                    alignment=ft.Alignment(0, 0),
                    content=ft.Text("T", size=22, weight=ft.FontWeight.BOLD, color=TEXT),
                ),
                ft.Container(height=14),
                item("home", "Início", ft.Icons.DASHBOARD, on_home),
                item("practice", "Treino", ft.Icons.KEYBOARD, on_practice),
                item("race", "Salas", ft.Icons.GROUPS, on_rooms),
                item("ranking", "Ranking", ft.Icons.EMOJI_EVENTS, on_ranking),
                item("profile", "Perfil", ft.Icons.PERSON, on_profile),
                ft.Container(expand=True),
                item("settings", "Ajustes", ft.Icons.SETTINGS, on_settings),
            ],
        ),
    )


def build_profile_chip(profile: dict[str, Any]) -> ft.Container:
    display_name = profile.get("display_name") or profile.get("username") or "jogador"
    username = profile.get("username", "jogador")
    initials = "".join(part[0] for part in display_name.split()[:2]).upper() or "T"
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=9, vertical=6),
        border=ft.Border.all(1, BORDER),
        border_radius=10,
        bgcolor=SURFACE,
        content=ft.Row(
            spacing=8,
            controls=[
                ft.Container(
                    width=30,
                    height=30,
                    border_radius=15,
                    bgcolor="#282239",
                    alignment=ft.Alignment(0, 0),
                    content=ft.Text(initials, size=10, color=VIOLET, weight=ft.FontWeight.BOLD),
                ),
                ft.Column(
                    spacing=0,
                    controls=[
                        ft.Text(display_name, size=10, color=TEXT, weight=ft.FontWeight.BOLD),
                        ft.Text(f"@{username}", size=9, color=MUTED),
                    ],
                ),
            ],
        ),
    )


def build_dashboard(
    profile: dict[str, Any],
    *,
    sessions: list[dict[str, Any]] | None = None,
    history_error: bool = False,
    on_practice: Callable[[], None],
    on_rooms: Callable[[], None],
    on_settings: Callable[[], None],
    on_logout: Callable[[], None],
    on_ranking: Callable[[], None] | None = None,
    on_profile: Callable[[], None] | None = None,
    global_rank: int | None = None,
    rank_loaded: bool = False,
) -> ft.Row:
    history_loaded = sessions is not None
    sessions = sessions or []
    latest = sessions[0] if sessions else None
    best_wpm = max((float(item.get("net_wpm", 0)) for item in sessions), default=0)
    recent = sessions[:5]
    recent_average = (
        sum(float(item.get("net_wpm", 0)) for item in recent) / len(recent) if recent else 0
    )
    average_accuracy = (
        sum(float(item.get("accuracy", 0)) for item in recent) / len(recent) if recent else 0
    )
    today = datetime.now().astimezone().date()
    sessions_today = sum(1 for item in sessions if _session_date(item.get("created_at")) == today)
    username = profile.get("username") or "jogador"
    today_value = (
        str(sessions_today)
        if history_loaded and not history_error
        else "—"
        if history_error
        else "…"
    )
    today_message = (
        "1 treino registrado hoje"
        if sessions_today == 1
        else f"{sessions_today} treinos registrados hoje"
        if history_loaded and sessions_today
        else "Que tal começar agora?"
        if history_loaded
        else "Histórico indisponível"
        if history_error
        else "Carregando atividade…"
    )

    sidebar = build_navigation_sidebar(
        "home",
        on_practice=on_practice,
        on_rooms=on_rooms,
        on_ranking=on_ranking,
        on_profile=on_profile,
        on_settings=on_settings,
    )
    profile_chip = build_profile_chip(profile)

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
                        ft.Text(
                            "TYPERUSH · SEU ESPAÇO", size=8, color=CYAN, weight=ft.FontWeight.BOLD
                        ),
                        ft.Text("Painel", size=18, color=TEXT, weight=ft.FontWeight.BOLD),
                    ],
                ),
                ft.Row(
                    spacing=8,
                    controls=[
                        ft.Button(
                            content=ft.Text("Preferências", size=10, color=TEXT),
                            icon=ft.Icons.TUNE,
                            on_click=lambda _: on_settings(),
                            bgcolor=SURFACE,
                            color=TEXT,
                        ),
                        profile_chip,
                        ft.IconButton(
                            icon=ft.Icons.LOGOUT,
                            tooltip="Sair da conta",
                            icon_color=MUTED,
                            on_click=lambda _: on_logout(),
                        ),
                    ],
                ),
            ],
        ),
    )

    if latest and best_wpm > float(latest.get("net_wpm", 0)):
        gap = round(best_wpm - float(latest.get("net_wpm", 0)))
        hero_title = f"Faltam {gap} WPM para um novo recorde pessoal."
        hero_copy = (
            f"Seus últimos {len(recent)} treinos ficaram em {recent_average:.0f} WPM. "
            f"Seu melhor é {best_wpm:.0f} WPM."
        )
    elif sessions:
        hero_title = f"Seu melhor ritmo é {best_wpm:.0f} WPM."
        hero_copy = "Faça mais uma sessão e veja até onde consegue levar seu recorde."
    elif history_error:
        hero_title = "Seu próximo recorde começa aqui."
        hero_copy = (
            "Não foi possível carregar o histórico agora. Você ainda pode começar um treino."
        )
    elif not history_loaded:
        hero_title = "Seu próximo recorde começa aqui."
        hero_copy = "Carregando seu histórico recente…"
    else:
        hero_title = "Seu próximo recorde começa aqui."
        hero_copy = "Complete um treino para acompanhar seu ritmo e seus melhores resultados."

    hero = ft.Container(
        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 8},
        padding=ft.Padding.symmetric(horizontal=20, vertical=17),
        border=ft.Border.all(1, "#322A4A"),
        border_radius=12,
        bgcolor="#171522",
        content=ft.Column(
            spacing=7,
            controls=[
                ft.Text(f"BEM-VINDO DE VOLTA, @{username.upper()}", size=8, color=CYAN),
                ft.Text(hero_title, size=23, color=TEXT, weight=ft.FontWeight.BOLD),
                ft.Text(hero_copy, size=9, color=MUTED),
                ft.Row(
                    wrap=True,
                    spacing=8,
                    controls=[
                        ft.Button(
                            content=ft.Text("Começar treino", size=10, color=TEXT),
                            icon=ft.Icons.PLAY_ARROW,
                            on_click=lambda _: on_practice(),
                            bgcolor=VIOLET,
                            color=TEXT,
                        ),
                        ft.Button(
                            content=ft.Text("Buscar partida", size=10, color=TEXT),
                            icon=ft.Icons.GROUPS,
                            on_click=lambda _: on_rooms(),
                            bgcolor="#242631",
                            color=TEXT,
                        ),
                    ],
                ),
            ],
        ),
    )

    # Posição real no ranking dos treinos (o jogo não tem sistema de elo).
    if not rank_loaded:
        rank_title, rank_copy = "—", "Carregando sua posição…"
    elif global_rank is not None:
        rank_title = f"#{global_rank} no ranking"
        rank_copy = "Pelo seu melhor WPM líquido nos treinos"
    else:
        rank_title, rank_copy = "Sem posição ainda", "Complete um treino para entrar no ranking"

    rank_card = ft.Container(
        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 4},
        padding=16,
        border=ft.Border.all(1, BORDER),
        border_radius=12,
        bgcolor=CARD,
        content=ft.Column(
            spacing=7,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text("RANKING GLOBAL", size=8, color=MUTED),
                        ft.Icon(ft.Icons.EMOJI_EVENTS, size=14, color=VIOLET),
                    ],
                ),
                ft.Row(
                    spacing=10,
                    controls=[
                        ft.Container(
                            width=36,
                            height=36,
                            border_radius=10,
                            bgcolor="#282239",
                            alignment=ft.Alignment(0, 0),
                            content=ft.Icon(ft.Icons.LEADERBOARD, size=20, color=VIOLET),
                        ),
                        ft.Column(
                            spacing=1,
                            controls=[
                                ft.Text(rank_title, size=14, color=TEXT, weight=ft.FontWeight.BOLD),
                                ft.Text(rank_copy, size=8, color=MUTED),
                            ],
                        ),
                    ],
                ),
                ft.Container(height=1, bgcolor=BORDER),
                ft.Button(
                    content=ft.Text("Abrir ranking", size=9, color=TEXT),
                    on_click=lambda _: (on_ranking or on_rooms)(),
                    bgcolor=SURFACE,
                    color=TEXT,
                ),
            ],
        ),
    )

    stat_group = ft.Container(
        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 9},
        padding=0,
        content=ft.ResponsiveRow(
            columns=12,
            spacing=8,
            run_spacing=8,
            controls=[
                _stat_card(
                    "MELHOR PESSOAL",
                    f"{best_wpm:.0f}" if sessions else "—",
                    "WPM líquido",
                    ft.Icons.BOLT,
                    VIOLET,
                ),
                _stat_card(
                    "PRECISÃO MÉDIA",
                    f"{average_accuracy:.1f}%" if recent else "—",
                    "últimos 5 treinos",
                    ft.Icons.GPS_FIXED,
                    CYAN,
                ),
                _stat_card(
                    "TREINOS",
                    str(len(sessions)) if history_loaded and not history_error else "—",
                    "no histórico recente",
                    ft.Icons.TIMER,
                    GREEN,
                ),
            ],
        ),
    )
    daily_card = ft.Container(
        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 3},
        padding=14,
        border=ft.Border.all(1, BORDER),
        border_radius=11,
        bgcolor=CARD,
        content=ft.Row(
            spacing=9,
            controls=[
                ft.Container(
                    width=34,
                    height=34,
                    border_radius=8,
                    bgcolor="#202923",
                    alignment=ft.Alignment(0, 0),
                    content=ft.Icon(ft.Icons.TODAY, size=16, color=GREEN),
                ),
                ft.Column(
                    expand=True,
                    spacing=2,
                    controls=[
                        ft.Text("HOJE", size=8, color=CYAN, weight=ft.FontWeight.BOLD),
                        ft.Text(
                            f"{today_value} treino" + ("s" if sessions_today != 1 else "")
                            if history_loaded and not history_error
                            else today_value,
                            size=13,
                            color=TEXT,
                            weight=ft.FontWeight.BOLD,
                        ),
                        ft.Text(today_message, size=8, color=MUTED),
                    ],
                ),
                ft.IconButton(
                    icon=ft.Icons.ARROW_FORWARD,
                    tooltip="Começar treino",
                    icon_color=VIOLET,
                    on_click=lambda _: on_practice(),
                ),
            ],
        ),
    )

    recent_card = _recent_sessions(sessions, history_loaded, history_error)
    leaderboard_card = _leaderboard_card(on_ranking)
    achievement_card = _achievement_card(sessions, history_loaded, history_error)

    content = ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=9,
        controls=[
            header,
            ft.ResponsiveRow(
                columns=12,
                spacing=10,
                run_spacing=10,
                controls=[hero, rank_card],
            ),
            ft.ResponsiveRow(
                columns=12,
                spacing=8,
                run_spacing=8,
                controls=[stat_group, daily_card],
            ),
            ft.ResponsiveRow(
                columns=12,
                spacing=9,
                run_spacing=9,
                controls=[
                    ft.Container(
                        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 6},
                        content=recent_card,
                    ),
                    ft.Container(
                        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 3},
                        content=leaderboard_card,
                    ),
                    ft.Container(
                        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 3},
                        content=achievement_card,
                    ),
                ],
            ),
        ],
    )
    return ft.Row(
        expand=True,
        spacing=0,
        controls=[
            sidebar,
            ft.Container(expand=True, padding=ft.Padding.only(left=13), content=content),
        ],
    )


def _session_date(value: Any) -> date | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone().date()
    except ValueError:
        return None


def _leaderboard_card(on_ranking: Callable[[], None] | None = None) -> ft.Container:
    return ft.Container(
        padding=12,
        border=ft.Border.all(1, BORDER),
        border_radius=11,
        bgcolor=CARD,
        content=ft.Column(
            spacing=8,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text("PLACAR", size=8, color=CYAN, weight=ft.FontWeight.BOLD),
                        ft.Icon(ft.Icons.LEADERBOARD_OUTLINED, size=13, color=VIOLET),
                    ],
                ),
                ft.Text("Ranking dos treinos", size=13, color=TEXT, weight=ft.FontWeight.BOLD),
                ft.Container(
                    expand=True,
                    alignment=ft.Alignment(0, 0),
                    padding=ft.Padding.symmetric(horizontal=8, vertical=13),
                    content=ft.Column(
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=6,
                        controls=[
                            ft.Icon(ft.Icons.EMOJI_EVENTS_OUTLINED, size=23, color=MUTED),
                            ft.Text(
                                "Veja quem tem o melhor WPM e em que posição você está.",
                                size=8,
                                color=MUTED,
                                text_align=ft.TextAlign.CENTER,
                            ),
                            *(
                                [
                                    ft.Button(
                                        content=ft.Text("Abrir ranking", size=9, color=TEXT),
                                        on_click=lambda _: on_ranking(),
                                        bgcolor=SURFACE,
                                        color=TEXT,
                                    )
                                ]
                                if on_ranking
                                else []
                            ),
                        ],
                    ),
                ),
            ],
        ),
    )


def _achievement_card(sessions: list[dict[str, Any]], loaded: bool, failed: bool) -> ft.Container:
    best_wpm = max((float(item.get("net_wpm", 0)) for item in sessions), default=0)
    best_accuracy = max((float(item.get("accuracy", 0)) for item in sessions), default=0)
    milestones = [
        (
            "Primeiro treino",
            min(len(sessions), 1),
            1,
            f"{min(len(sessions), 1)} / 1",
            "Conquistado" if sessions else "Meta: 1 treino",
        ),
        (
            "Precisão de 95%",
            min(best_accuracy, 95),
            95,
            f"{best_accuracy:.1f}%" if sessions else "—",
            "Conquistado" if best_accuracy >= 95 else "Meta: 95%",
        ),
        (
            "Marca de 100 WPM",
            min(best_wpm, 100),
            100,
            f"{best_wpm:.0f} WPM" if sessions else "—",
            "Conquistado" if best_wpm >= 100 else "Meta: 100 WPM",
        ),
    ]
    rows: list[ft.Control] = []
    for label, value, target, progress_value, status_label in milestones:
        progress = value / target if target else 0
        rows.append(
            ft.Row(
                spacing=7,
                controls=[
                    ft.Container(
                        width=25,
                        height=25,
                        border_radius=7,
                        bgcolor="#242032",
                        alignment=ft.Alignment(0, 0),
                        content=ft.Icon(ft.Icons.STARS, size=13, color=VIOLET),
                    ),
                    ft.Column(
                        expand=True,
                        spacing=3,
                        controls=[
                            ft.Text(label, size=8, color=TEXT),
                            ft.ProgressBar(
                                value=progress, color=VIOLET, bgcolor="#252833", bar_height=3
                            ),
                        ],
                    ),
                    ft.Column(
                        horizontal_alignment=ft.CrossAxisAlignment.END,
                        spacing=1,
                        controls=[
                            ft.Text(progress_value, size=7, color=MUTED),
                            ft.Text(
                                status_label,
                                size=6,
                                color=GREEN if status_label == "Conquistado" else FAINT,
                            ),
                        ],
                    ),
                ],
            )
        )
    return ft.Container(
        padding=12,
        border=ft.Border.all(1, BORDER),
        border_radius=11,
        bgcolor=CARD,
        content=ft.Column(
            spacing=9,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text("CONQUISTAS", size=8, color=CYAN, weight=ft.FontWeight.BOLD),
                        ft.Icon(ft.Icons.MILITARY_TECH_OUTLINED, size=13, color=VIOLET),
                    ],
                ),
                ft.Text("Marcos pessoais", size=13, color=TEXT, weight=ft.FontWeight.BOLD),
                *(
                    rows
                    if loaded and not failed
                    else [
                        ft.Text(
                            "Histórico indisponível." if failed else "Carregando progresso…",
                            size=8,
                            color=MUTED,
                        )
                    ]
                ),
                ft.Text("Calculado pelo histórico recente", size=7, color=FAINT),
            ],
        ),
    )


def _stat_card(label: str, value: str, note: str, icon: str, accent: str) -> ft.Container:
    return ft.Container(
        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 4},
        padding=9,
        border=ft.Border.all(1, BORDER),
        border_radius=10,
        bgcolor=CARD,
        content=ft.Column(
            spacing=4,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text(label, size=8, color=MUTED),
                        ft.Icon(icon, size=15, color=accent),
                    ],
                ),
                ft.Text(value, size=22, color=TEXT, weight=ft.FontWeight.BOLD),
                ft.Text(note, size=8, color=MUTED),
            ],
        ),
    )


def _recent_sessions(sessions: list[dict[str, Any]], loaded: bool, failed: bool) -> ft.Container:
    header = ft.Row(
        controls=[
            ft.Container(width=38, content=ft.Text("MODO", size=7, color=FAINT)),
            ft.Container(expand=True, content=ft.Text("TREINO", size=7, color=FAINT)),
            ft.Container(
                width=48, alignment=ft.Alignment(1, 0), content=ft.Text("WPM", size=7, color=FAINT)
            ),
            ft.Container(
                width=43,
                alignment=ft.Alignment(1, 0),
                content=ft.Text("PRECISÃO", size=7, color=FAINT),
            ),
            ft.Container(
                width=63,
                alignment=ft.Alignment(1, 0),
                content=ft.Text("QUANDO", size=7, color=FAINT),
            ),
        ],
    )
    rows: list[ft.Control] = [header]
    for item in sessions[:5]:
        difficulty = {"easy": "Fácil", "medium": "Médio", "hard": "Difícil"}.get(
            item.get("difficulty"), "Treino"
        )
        rows.append(
            ft.Container(
                padding=ft.Padding.symmetric(vertical=7),
                border=ft.Border.only(top=ft.BorderSide(1, BORDER)),
                content=ft.Row(
                    spacing=4,
                    controls=[
                        ft.Container(
                            width=38,
                            padding=ft.Padding.symmetric(horizontal=5, vertical=3),
                            border_radius=4,
                            bgcolor="#242032",
                            content=ft.Text(
                                "Solo", size=7, color=VIOLET, weight=ft.FontWeight.BOLD
                            ),
                        ),
                        ft.Column(
                            expand=True,
                            spacing=2,
                            controls=[
                                ft.Text(
                                    item.get("text_title") or "Treino solo",
                                    size=8,
                                    color=TEXT,
                                    max_lines=1,
                                ),
                                ft.Text(
                                    f"{difficulty} · {item.get('language', 'pt-BR')}",
                                    size=7,
                                    color=MUTED,
                                ),
                            ],
                        ),
                        ft.Container(
                            width=48,
                            alignment=ft.Alignment(1, 0),
                            content=ft.Text(
                                f"{float(item.get('net_wpm', 0)):.0f}",
                                size=9,
                                color=TEXT,
                                weight=ft.FontWeight.BOLD,
                            ),
                        ),
                        ft.Container(
                            width=43,
                            alignment=ft.Alignment(1, 0),
                            content=ft.Text(
                                f"{float(item.get('accuracy', 0)):.1f}%", size=8, color=MUTED
                            ),
                        ),
                        ft.Container(
                            width=63,
                            alignment=ft.Alignment(1, 0),
                            content=ft.Text(
                                _format_date(item.get("created_at")), size=7, color=MUTED
                            ),
                        ),
                    ],
                ),
            )
        )
    if not sessions:
        message = (
            "Histórico indisponível."
            if failed
            else "Complete seu primeiro treino para ver os resultados aqui."
            if loaded
            else "Carregando seus treinos recentes…"
        )
        rows.append(
            ft.Container(
                expand=True,
                padding=ft.Padding.symmetric(vertical=25),
                alignment=ft.Alignment(0, 0),
                content=ft.Text(message, size=9, color=MUTED, text_align=ft.TextAlign.CENTER),
            )
        )
    return ft.Container(
        padding=12,
        border=ft.Border.all(1, BORDER),
        border_radius=11,
        bgcolor=CARD,
        content=ft.Column(
            spacing=7,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Column(
                            spacing=2,
                            controls=[
                                ft.Text(
                                    "ÚLTIMOS RESULTADOS",
                                    size=8,
                                    color=CYAN,
                                    weight=ft.FontWeight.BOLD,
                                ),
                                ft.Text(
                                    "Treinos recentes",
                                    size=13,
                                    color=TEXT,
                                    weight=ft.FontWeight.BOLD,
                                ),
                            ],
                        ),
                        ft.Text(f"{min(len(sessions), 5)} de {len(sessions)}", size=7, color=MUTED)
                        if sessions
                        else ft.Container(),
                    ],
                ),
                *rows,
            ],
        ),
    )


def _format_date(value: Any) -> str:
    if not value:
        return ""
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return ""
    return parsed.astimezone().strftime("%d/%m · %H:%M")


def build_line_chart_png(values: list[float]) -> bytes:
    width, height = 900, 180
    pixels = bytearray(width * height * 4)

    def pixel(x: int, y: int, color: tuple[int, int, int, int]) -> None:
        if 0 <= x < width and 0 <= y < height:
            offset = (y * width + x) * 4
            pixels[offset : offset + 4] = bytes(color)

    def line(
        start: tuple[int, int], end: tuple[int, int], color: tuple[int, int, int, int]
    ) -> None:
        x0, y0 = start
        x1, y1 = end
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        step_x = 1 if x0 < x1 else -1
        step_y = 1 if y0 < y1 else -1
        error = dx + dy
        while True:
            for thickness in range(-1, 2):
                pixel(x0, y0 + thickness, color)
            if x0 == x1 and y0 == y1:
                break
            doubled = 2 * error
            if doubled >= dy:
                error += dy
                x0 += step_x
            if doubled <= dx:
                error += dx
                y0 += step_y

    for grid_y in (24, 66, 108, 150):
        for grid_x in range(width):
            pixel(grid_x, grid_y, (42, 44, 55, 230))

    if len(values) == 1:
        values = [values[0], values[0]]
    minimum, maximum = min(values), max(values)
    spread = maximum - minimum or 1
    points = [
        (
            round(18 + index * (width - 36) / (len(values) - 1)),
            round(height - 18 - (value - minimum) / spread * (height - 48)),
        )
        for index, value in enumerate(values)
    ]

    baseline = height - 14
    for index in range(len(points) - 1):
        (x0, y0), (x1, y1) = points[index], points[index + 1]
        span = max(1, x1 - x0)
        for x in range(x0, x1 + 1):
            ratio = (x - x0) / span
            curve_y = round(y0 + (y1 - y0) * ratio)
            for y in range(curve_y, baseline):
                pixel(x, y, (148, 113, 255, 28))

    for start, end in zip(points, points[1:], strict=False):
        line(start, end, (148, 113, 255, 255))
    for index, (x, y) in enumerate(points):
        color = (66, 202, 212, 255) if index == len(points) - 1 else (196, 181, 253, 255)
        for dx in range(-4, 5):
            for dy in range(-4, 5):
                if dx * dx + dy * dy <= 16:
                    pixel(x + dx, y + dy, color)

    raw = b"".join(
        b"\x00" + bytes(pixels[row * width * 4 : (row + 1) * width * 4]) for row in range(height)
    )

    def chunk(name: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + name
            + data
            + struct.pack(">I", zlib.crc32(name + data) & 0xFFFFFFFF)
        )

    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )
