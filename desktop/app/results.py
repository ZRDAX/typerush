from collections.abc import Callable, Sequence

import flet as ft

from desktop.app.dashboard import build_line_chart_png
from typerush_core.typing import TypingMetrics

BACKGROUND = "#0B0D12"
CARD = "#13151C"
TEXT = "#F2F3F7"
MUTED = "#898D9A"
VIOLET = "#9471FF"
CYAN = "#42CAD4"


def build_training_result(
    metrics: TypingMetrics,
    *,
    text_title: str,
    wpm_samples: Sequence[float],
    on_replay: Callable[[], object],
    on_new_text: Callable[[], object],
    persistence_status: ft.Text | None = None,
) -> ft.Column:
    samples = list(wpm_samples[-32:]) or [metrics.net_wpm]
    chart = ft.Image(
        src=build_line_chart_png(samples),
        expand=True,
        height=132,
        fit=ft.BoxFit.FILL,
        filter_quality=ft.FilterQuality.HIGH,
    )

    def stat(label: str, value: str, note: str = "") -> ft.Container:
        return ft.Container(
            col={ft.ResponsiveRowBreakpoint.XS: 6, ft.ResponsiveRowBreakpoint.MD: 6},
            padding=12,
            border_radius=12,
            bgcolor=BACKGROUND,
            content=ft.Column(
                spacing=4,
                controls=[
                    ft.Text(label.upper(), size=9, color=MUTED, weight=ft.FontWeight.BOLD),
                    ft.Text(value, size=22, color=TEXT, weight=ft.FontWeight.BOLD),
                    ft.Text(note, size=10, color=MUTED),
                ],
            ),
        )

    return ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=20,
        controls=[
            *([persistence_status] if persistence_status is not None else []),
            ft.ResponsiveRow(
                columns=12,
                spacing=12,
                run_spacing=8,
                controls=[
                    ft.Container(
                        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 7},
                        content=ft.Column(
                            spacing=5,
                            controls=[
                                ft.Text(
                                    "TYPERUSH · SOLO PRACTICE",
                                    size=11,
                                    color=CYAN,
                                    weight=ft.FontWeight.BOLD,
                                ),
                                ft.Text(
                                    "Resultado do treino",
                                    size=30,
                                    color=TEXT,
                                    weight=ft.FontWeight.BOLD,
                                ),
                            ],
                        ),
                    ),
                    ft.Container(
                        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 5},
                        alignment=ft.Alignment(1, 0),
                        content=ft.Text(text_title or "Treino concluído", color=MUTED, size=13),
                    ),
                ],
            ),
            ft.ResponsiveRow(
                columns=12,
                spacing=16,
                run_spacing=16,
                controls=[
                    ft.Container(
                        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 8},
                        content=ft.Column(
                            spacing=16,
                            controls=[
                                ft.Container(
                                    padding=24,
                                    border_radius=18,
                                    border=ft.Border.all(1, "#20222B"),
                                    bgcolor=CARD,
                                    content=ft.ResponsiveRow(
                                        columns=12,
                                        spacing=12,
                                        run_spacing=12,
                                        controls=[
                                            ft.Container(
                                                col={
                                                    ft.ResponsiveRowBreakpoint.XS: 12,
                                                    ft.ResponsiveRowBreakpoint.MD: 6,
                                                },
                                                content=ft.Column(
                                                    spacing=0,
                                                    controls=[
                                                        ft.Text(
                                                            "WPM LÍQUIDO",
                                                            color=MUTED,
                                                            size=11,
                                                            weight=ft.FontWeight.BOLD,
                                                        ),
                                                        ft.Row(
                                                            spacing=8,
                                                            vertical_alignment=ft.CrossAxisAlignment.END,
                                                            controls=[
                                                                ft.Text(
                                                                    f"{metrics.net_wpm:.0f}",
                                                                    size=82,
                                                                    color=TEXT,
                                                                    weight=ft.FontWeight.BOLD,
                                                                ),
                                                                ft.Text(
                                                                    "WPM",
                                                                    size=14,
                                                                    color=CYAN,
                                                                    weight=ft.FontWeight.BOLD,
                                                                ),
                                                            ],
                                                        ),
                                                        ft.Text(
                                                            "Velocidade correta durante a sessão",
                                                            size=12,
                                                            color=MUTED,
                                                        ),
                                                    ],
                                                ),
                                            ),
                                            ft.Container(
                                                col={
                                                    ft.ResponsiveRowBreakpoint.XS: 12,
                                                    ft.ResponsiveRowBreakpoint.MD: 6,
                                                },
                                                content=ft.ResponsiveRow(
                                                    columns=12,
                                                    spacing=8,
                                                    run_spacing=8,
                                                    controls=[
                                                        stat(
                                                            "Precisão",
                                                            f"{metrics.accuracy:.1f}%",
                                                            "caracteres corretos",
                                                        ),
                                                        stat(
                                                            "Tempo",
                                                            _format_time(metrics.elapsed_seconds),
                                                            "duração",
                                                        ),
                                                    ],
                                                ),
                                            ),
                                        ],
                                    ),
                                ),
                                ft.Container(
                                    padding=20,
                                    border_radius=18,
                                    border=ft.Border.all(1, "#20222B"),
                                    bgcolor=CARD,
                                    content=ft.Column(
                                        spacing=12,
                                        controls=[
                                            ft.Text(
                                                "RITMO AO LONGO DO TREINO",
                                                size=11,
                                                color=MUTED,
                                                weight=ft.FontWeight.BOLD,
                                            ),
                                            ft.Container(height=132, content=chart),
                                            ft.Row(
                                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                                controls=[
                                                    ft.Text("INÍCIO", size=9, color=MUTED),
                                                    ft.Text("WPM líquido", size=10, color=VIOLET),
                                                    ft.Text("FIM", size=9, color=MUTED),
                                                ],
                                            ),
                                        ],
                                    ),
                                ),
                            ],
                        ),
                    ),
                    ft.Container(
                        col={ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 4},
                        content=ft.Column(
                            spacing=12,
                            controls=[
                                ft.Container(
                                    padding=18,
                                    border_radius=18,
                                    border=ft.Border.all(1, "#20222B"),
                                    bgcolor=CARD,
                                    content=ft.Column(
                                        spacing=12,
                                        controls=[
                                            ft.Text(
                                                "RESUMO DA SESSÃO",
                                                size=11,
                                                color=MUTED,
                                                weight=ft.FontWeight.BOLD,
                                            ),
                                            ft.ResponsiveRow(
                                                columns=12,
                                                spacing=8,
                                                run_spacing=8,
                                                controls=[
                                                    stat(
                                                        "WPM bruto",
                                                        f"{metrics.raw_wpm:.0f}",
                                                        "ritmo total",
                                                    ),
                                                    stat(
                                                        "Erros",
                                                        str(metrics.errors),
                                                        "cometidos",
                                                    ),
                                                    stat(
                                                        "Corrigidos",
                                                        str(metrics.corrected_errors),
                                                        "backspace",
                                                    ),
                                                    stat(
                                                        "Caracteres",
                                                        str(metrics.characters_typed),
                                                        "digitados",
                                                    ),
                                                ],
                                            ),
                                        ],
                                    ),
                                ),
                                ft.Button(
                                    content=ft.Text("Tentar novamente", color=TEXT),
                                    icon=ft.Icons.REPLAY,
                                    on_click=lambda _: on_replay(),
                                    bgcolor=VIOLET,
                                    color=TEXT,
                                ),
                                ft.Button(
                                    content=ft.Text("Novo texto", color=TEXT),
                                    icon=ft.Icons.REFRESH,
                                    on_click=lambda _: on_new_text(),
                                    bgcolor=CARD,
                                    color=TEXT,
                                ),
                            ],
                        ),
                    ),
                ],
            ),
        ],
    )


def _format_time(seconds: float) -> str:
    total = int(seconds)
    minutes, remaining = divmod(total, 60)
    return f"{minutes:02d}:{remaining:02d}"
