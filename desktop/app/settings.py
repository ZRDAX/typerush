from __future__ import annotations

import os
from collections.abc import Callable
from typing import Any

import flet as ft

from desktop.app.dashboard import build_navigation_sidebar, build_profile_chip
from desktop.app.services.account import AccountApi

BACKGROUND = "#0B0D12"
CARD = "#13151C"
TEXT = "#F2F3F7"
MUTED = "#898D9A"
VIOLET = "#9471FF"
CYAN = "#42CAD4"
API_URL = os.getenv("TYPERUSH_API_URL", "http://127.0.0.1:8001").rstrip("/")


def build_settings_screen(
    page: ft.Page,
    access_token: str,
    *,
    profile: dict[str, Any] | None = None,
    on_back: Callable[[], None],
    on_practice: Callable[[], None] | None = None,
    on_rooms: Callable[[], None] | None = None,
    on_preferences_changed: Callable[[dict[str, Any]], None],
) -> ft.Row:
    api = AccountApi(API_URL)
    preferences: dict[str, Any] = {}
    status = ft.Text("Carregando preferências…", size=11, color=MUTED)
    caret = ft.Dropdown(
        label="Estilo do cursor",
        value="line",
        disabled=True,
        options=[
            ft.DropdownOption(key="line", text="Linha"),
            ft.DropdownOption(key="block", text="Bloco"),
            ft.DropdownOption(key="underline", text="Sublinhado"),
        ],
        on_select=lambda event: page.run_task(save, "caret", event.control.value),
    )
    text_size = ft.Dropdown(
        label="Tamanho do texto",
        value="M",
        disabled=True,
        options=[
            ft.DropdownOption(key="S", text="Pequeno"),
            ft.DropdownOption(key="M", text="Médio"),
            ft.DropdownOption(key="L", text="Grande"),
            ft.DropdownOption(key="XL", text="Extra grande"),
        ],
        on_select=lambda event: page.run_task(save, "text_size", event.control.value),
    )
    live_stats = ft.Dropdown(
        label="Métricas durante o treino",
        value="full",
        disabled=True,
        options=[
            ft.DropdownOption(key="off", text="Ocultas"),
            ft.DropdownOption(key="minimal", text="Essenciais"),
            ft.DropdownOption(key="full", text="Todas"),
        ],
        on_select=lambda event: page.run_task(save, "live_stats", event.control.value),
    )
    stop_on_error = ft.Switch(
        label="Parar quando errar",
        value=False,
        disabled=True,
        on_change=lambda event: page.run_task(save, "stop_on_error", event.control.value),
        active_color=VIOLET,
    )
    preview_text = ft.Text(
        "the quick brown fox jumps over the lazy dog",
        size=20,
        font_family="JetBrains Mono",
        font_family_fallback=["Consolas", "monospace"],
        color=CYAN,
    )

    async def save(key: str, value: Any) -> None:
        old_value = preferences.get(key)
        status.value = "Salvando automaticamente…"
        status.color = MUTED
        page.update()
        try:
            updated = await api.update_settings(access_token, {key: value})
        except RuntimeError as error:
            status.value = str(error)
            status.color = "#F29A9A"
            control = {
                "caret": caret,
                "text_size": text_size,
                "live_stats": live_stats,
                "stop_on_error": stop_on_error,
            }[key]
            control.value = old_value
        else:
            preferences.update(updated)
            apply_preview()
            on_preferences_changed(dict(preferences))
            status.value = "Preferências salvas na sua conta."
            status.color = CYAN
        page.update()

    def apply_preview() -> None:
        size = {"S": 16, "M": 20, "L": 25, "XL": 30}.get(
            preferences.get("text_size", "M"), 20
        )
        preview_text.size = size
        preview_text.spans = _preview_spans(preferences.get("caret", "line"))

    async def load() -> None:
        try:
            values = await api.get_settings(access_token)
        except RuntimeError as error:
            status.value = str(error)
            status.color = "#F29A9A"
            page.update()
            return
        preferences.update(values)
        caret.value = values["caret"]
        text_size.value = values["text_size"]
        live_stats.value = values["live_stats"]
        stop_on_error.value = values["stop_on_error"]
        for control in (caret, text_size, live_stats, stop_on_error):
            control.disabled = False
        apply_preview()
        on_preferences_changed(dict(preferences))
        status.value = "Preferências carregadas da sua conta."
        status.color = MUTED
        page.update()

    def preference_row(title: str, description: str, control: ft.Control) -> ft.Container:
        return ft.Container(
            padding=ft.Padding.symmetric(vertical=10),
            border=ft.Border.only(bottom=ft.BorderSide(1, "#252731")),
            content=ft.ResponsiveRow(
                columns=12,
                run_spacing=8,
                controls=[
                    ft.Container(
                        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 7},
                        content=ft.Column(
                            spacing=3,
                            controls=[
                                ft.Text(title, size=13, color=TEXT),
                                ft.Text(description, size=10, color=MUTED),
                            ],
                        ),
                    ),
                    ft.Container(
                        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 5},
                        content=control,
                    ),
                ],
            ),
        )

    layout = ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=18,
        controls=[
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Row(
                        spacing=10,
                        controls=[
                            ft.Text("TypeRush_", size=18, weight=ft.FontWeight.BOLD, color=TEXT),
                            ft.Text("SETTINGS", size=9, color=MUTED),
                        ],
                    ),
                    ft.Row(
                        spacing=9,
                        controls=[
                            build_profile_chip(profile or {}),
                            ft.Button(
                                content=ft.Text("← Dashboard", color=TEXT),
                                on_click=lambda _: on_back(),
                                bgcolor=CARD,
                            ),
                        ],
                    ),
                ],
            ),
            ft.Text("Settings", size=28, weight=ft.FontWeight.BOLD, color=TEXT),
            ft.ResponsiveRow(
                columns=12,
                spacing=16,
                run_spacing=16,
                controls=[
                    ft.Container(
                        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 3},
                        padding=16,
                        border_radius=12,
                        bgcolor=CARD,
                        content=ft.Column(
                            spacing=8,
                            controls=[
                                ft.Text("PREFERENCES", size=9, color=MUTED),
                                ft.Container(
                                    padding=10,
                                    bgcolor="#22242D",
                                    border_radius=7,
                                    content=ft.Text("Typing", color=TEXT, size=12),
                                ),
                                ft.Text("Appearance · em breve", color="#626674", size=11),
                                ft.Text("Sound · em breve", color="#626674", size=11),
                                ft.Text("Keyboard · em breve", color="#626674", size=11),
                                ft.Text("Account · em breve", color="#626674", size=11),
                                ft.Text("Privacy · em breve", color="#626674", size=11),
                            ],
                        ),
                    ),
                    ft.Container(
                        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 9},
                        padding=20,
                        border_radius=12,
                        border=ft.Border.all(1, "#22242D"),
                        bgcolor=CARD,
                        content=ft.Column(
                            spacing=12,
                            controls=[
                                ft.Text("Typing", size=18, weight=ft.FontWeight.BOLD, color=TEXT),
                                ft.Text("Prévia ao vivo", size=10, color=MUTED),
                                ft.Container(
                                    padding=16,
                                    border_radius=10,
                                    bgcolor=BACKGROUND,
                                    content=preview_text,
                                ),
                                preference_row(
                                    "Estilo do cursor",
                                    "Define a marcação da próxima letra na prévia e no treino.",
                                    caret,
                                ),
                                preference_row(
                                    "Tamanho do texto",
                                    "Aplicado ao texto-alvo durante a digitação.",
                                    text_size,
                                ),
                                preference_row(
                                    "Métricas ao vivo",
                                    "Escolha o nível de detalhe mostrado durante o treino.",
                                    live_stats,
                                ),
                                preference_row(
                                    "Parar no erro",
                                    "Exige corrigir a letra antes de avançar.",
                                    stop_on_error,
                                ),
                                status,
                            ],
                        ),
                    ),
                ],
            ),
        ],
    )
    page.run_task(load)
    sidebar = build_navigation_sidebar(
        "settings",
        on_home=on_back,
        on_practice=on_practice,
        on_rooms=on_rooms,
    )
    return ft.Row(
        expand=True,
        spacing=0,
        controls=[
            sidebar,
            ft.Container(expand=True, padding=ft.Padding.only(left=18), content=layout),
        ],
    )


def _preview_spans(caret_style: str) -> list[ft.TextSpan]:
    text = "the quick brown fox jumps over the lazy dog"
    next_index = 11
    spans: list[ft.TextSpan] = []
    if caret_style == "line":
        spans.append(ft.TextSpan(text=text[:next_index], style=ft.TextStyle(color=CYAN)))
        spans.append(
            ft.TextSpan(
                text="▏",
                style=ft.TextStyle(color=CYAN, weight=ft.FontWeight.BOLD),
            )
        )
        spans.append(ft.TextSpan(text=text[next_index:], style=ft.TextStyle(color=TEXT)))
    elif caret_style == "block":
        spans.extend(
            [
                ft.TextSpan(text=text[:next_index], style=ft.TextStyle(color=CYAN)),
                ft.TextSpan(
                    text=text[next_index],
                    style=ft.TextStyle(color=BACKGROUND, bgcolor=CYAN),
                ),
                ft.TextSpan(text=text[next_index + 1 :], style=ft.TextStyle(color=TEXT)),
            ]
        )
    else:
        spans.extend(
            [
                ft.TextSpan(text=text[:next_index], style=ft.TextStyle(color=CYAN)),
                ft.TextSpan(
                    text=text[next_index],
                    style=ft.TextStyle(color=TEXT, decoration=ft.TextDecoration.UNDERLINE),
                ),
                ft.TextSpan(text=text[next_index + 1 :], style=ft.TextStyle(color=TEXT)),
            ]
        )
    return spans
