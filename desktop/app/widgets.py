"""Peças visuais pequenas usadas por mais de uma tela."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from desktop.app.dashboard import BORDER, MUTED, SURFACE, TEXT


def segmented(
    options: dict[str, str],
    selected: str,
    on_change: Callable[[str], None],
    *,
    disabled: bool = False,
) -> ft.Container:
    """Botões lado a lado; o escolhido fica destacado (como no mockup)."""
    return ft.Container(
        padding=3,
        border_radius=8,
        bgcolor=SURFACE,
        border=ft.Border.all(1, BORDER),
        content=ft.Row(
            spacing=3,
            controls=[
                ft.Container(
                    expand=True,
                    height=30,
                    border_radius=6,
                    alignment=ft.Alignment(0, 0),
                    bgcolor="#2A2D38" if key == selected else None,
                    ink=key != selected and not disabled,
                    on_click=(lambda _, k=key: on_change(k))
                    if key != selected and not disabled
                    else None,
                    content=ft.Text(
                        label,
                        size=10,
                        color=TEXT if key == selected else MUTED,
                        weight=ft.FontWeight.BOLD if key == selected else None,
                    ),
                )
                for key, label in options.items()
            ],
        ),
    )
