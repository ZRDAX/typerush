from collections.abc import Callable, Sequence

import flet as ft

from desktop.app.dashboard import build_line_chart_png
from desktop.app.screen import Screen
from typerush_core.typing import TypingMetrics

BACKGROUND = "#0B0D12"
CARD = "#13151C"
TEXT = "#F2F3F7"
MUTED = "#898D9A"
VIOLET = "#9471FF"
CYAN = "#42CAD4"


class TrainingResultScreen(Screen):
    """Summary shown when a solo training ends: metrics, pace chart and next steps."""

    title = "TypeRush · Resultado"

    def __init__(
        self,
        metrics: TypingMetrics,
        *,
        text_title: str,
        wpm_samples: Sequence[float],
        on_replay: Callable[[], object],
        on_new_text: Callable[[], object],
        persistence_status: ft.Text | None = None,
        on_exit: Callable[[], object] | None = None,
    ) -> None:
        self._metrics = metrics
        self._text_title = text_title
        self._wpm_samples = list(wpm_samples)
        self._on_replay = on_replay
        self._on_new_text = on_new_text
        self._persistence_status = persistence_status
        self._on_exit = on_exit

    def build(self) -> ft.Column:
        status = [self._persistence_status] if self._persistence_status is not None else []
        two_thirds = {ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 8}
        one_third = {ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 4}
        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=20,
            controls=[
                *status,
                self._header(),
                ft.ResponsiveRow(
                    columns=12,
                    spacing=16,
                    run_spacing=16,
                    controls=[
                        ft.Container(
                            col=two_thirds,
                            content=ft.Column(
                                spacing=16, controls=[self._speed_card(), self._pace_card()]
                            ),
                        ),
                        ft.Container(
                            col=one_third,
                            content=ft.Column(
                                spacing=12, controls=[self._summary_card(), *self._actions()]
                            ),
                        ),
                    ],
                ),
            ],
        )

    def _header(self) -> ft.ResponsiveRow:
        return ft.ResponsiveRow(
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
                                "TYPERUSH · TREINO SOLO",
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
                    content=ft.Text(self._text_title or "Treino concluído", color=MUTED, size=13),
                ),
            ],
        )

    def _speed_card(self) -> ft.Container:
        net_wpm = ft.Column(
            spacing=0,
            controls=[
                ft.Text("WPM LÍQUIDO", color=MUTED, size=11, weight=ft.FontWeight.BOLD),
                ft.Row(
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.END,
                    controls=[
                        ft.Text(
                            f"{self._metrics.net_wpm:.0f}",
                            size=82,
                            color=TEXT,
                            weight=ft.FontWeight.BOLD,
                        ),
                        ft.Text("WPM", size=14, color=CYAN, weight=ft.FontWeight.BOLD),
                    ],
                ),
                ft.Text("Velocidade correta durante a sessão", size=12, color=MUTED),
            ],
        )
        accuracy_and_time = ft.ResponsiveRow(
            columns=12,
            spacing=8,
            run_spacing=8,
            controls=[
                self._stat("Precisão", f"{self._metrics.accuracy:.1f}%", "caracteres corretos"),
                self._stat("Tempo", _format_time(self._metrics.elapsed_seconds), "duração"),
            ],
        )
        half = {ft.ResponsiveRowBreakpoint.XS: 12, ft.ResponsiveRowBreakpoint.MD: 6}
        return self._card(
            ft.ResponsiveRow(
                columns=12,
                spacing=12,
                run_spacing=12,
                controls=[
                    ft.Container(col=half, content=net_wpm),
                    ft.Container(col=half, content=accuracy_and_time),
                ],
            ),
            padding=24,
        )

    def _pace_card(self) -> ft.Container:
        samples = self._wpm_samples[-32:] or [self._metrics.net_wpm]
        chart = ft.Image(
            src=build_line_chart_png(samples),
            expand=True,
            height=132,
            fit=ft.BoxFit.FILL,
            filter_quality=ft.FilterQuality.HIGH,
        )
        return self._card(
            ft.Column(
                spacing=12,
                controls=[
                    ft.Text(
                        "RITMO AO LONGO DO TREINO",
                        size=11,
                        color=MUTED,
                        weight=ft.FontWeight.BOLD,
                    ),
                    # Numa linha, ``expand`` faz o gráfico ocupar a largura toda do card.
                    ft.Container(height=132, content=ft.Row(controls=[chart])),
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
            padding=20,
        )

    def _summary_card(self) -> ft.Container:
        metrics = self._metrics
        return self._card(
            ft.Column(
                spacing=12,
                controls=[
                    ft.Text("RESUMO DA SESSÃO", size=11, color=MUTED, weight=ft.FontWeight.BOLD),
                    ft.ResponsiveRow(
                        columns=12,
                        spacing=8,
                        run_spacing=8,
                        controls=[
                            self._stat("WPM bruto", f"{metrics.raw_wpm:.0f}", "ritmo total"),
                            self._stat("Erros", str(metrics.errors), "cometidos"),
                            self._stat("Corrigidos", str(metrics.corrected_errors), "backspace"),
                            self._stat("Caracteres", str(metrics.characters_typed), "digitados"),
                        ],
                    ),
                ],
            ),
            padding=18,
        )

    def _actions(self) -> list[ft.Button]:
        return [
            ft.Button(
                content=ft.Text("Tentar novamente", color=TEXT),
                icon=ft.Icons.REPLAY,
                on_click=lambda _: self._on_replay(),
                bgcolor=VIOLET,
                color=TEXT,
            ),
            ft.Button(
                content=ft.Text("Novo texto", color=TEXT),
                icon=ft.Icons.REFRESH,
                on_click=lambda _: self._on_new_text(),
                bgcolor=CARD,
                color=TEXT,
            ),
            *(
                [
                    ft.Button(
                        content=ft.Text("Voltar ao painel", color=TEXT),
                        icon=ft.Icons.HOME_OUTLINED,
                        on_click=lambda _: self._on_exit(),
                        bgcolor=CARD,
                        color=TEXT,
                    )
                ]
                if self._on_exit is not None
                else []
            ),
        ]

    @staticmethod
    def _card(content: ft.Control, *, padding: int) -> ft.Container:
        return ft.Container(
            padding=padding,
            border_radius=18,
            border=ft.Border.all(1, "#20222B"),
            bgcolor=CARD,
            content=content,
        )

    @staticmethod
    def _stat(label: str, value: str, note: str = "") -> ft.Container:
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


def _format_time(seconds: float) -> str:
    total = int(seconds)
    minutes, remaining = divmod(total, 60)
    return f"{minutes:02d}:{remaining:02d}"
