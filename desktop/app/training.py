import asyncio
import time
from typing import Any
from uuid import uuid4

import flet as ft

from desktop.app.api_config import API_URL
from typerush_core.generator import DIFFICULTY_TITLES, text_generator
from typerush_core.typing import TypingMetrics, TypingSession

from .auth import AuthenticatedAccount, DesktopAuthService, build_auth_screen
from .caret import caret_renderer
from .dashboard import build_dashboard
from .profile import ProfileScreen
from .ranking import RankingScreen
from .results import TrainingResultScreen
from .screen import Navigation
from .services.account import AccountApi
from .services.stats import StatsApi
from .settings import build_settings_screen
from .social import build_rooms_screen

BACKGROUND = "#0B0D12"
CARD = "#13151C"
CARD_SOFT = "#101116"
TEXT = "#F2F3F7"
MUTED = "#898D9A"
VIOLET = "#9471FF"
CYAN = "#42CAD4"


async def build_training(page: ft.Page) -> None:
    page.title = "TypeRush · Treino"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = BACKGROUND
    page.padding = 24
    page.window.width = 1440
    page.window.height = 900
    page.window.min_width = 720
    page.window.min_height = 620
    page.theme = ft.Theme(color_scheme_seed=VIOLET, font_family="Mulish")

    session: TypingSession | None = None
    text_record: dict[str, Any] | None = None
    session_id = None
    selected_difficulty = "medium"
    result_shown = False
    wpm_samples: list[float] = []
    last_sample_at: float | None = None
    auth_service = DesktopAuthService()
    page.run_task(auth_service.prepare)
    account_api = AccountApi(API_URL)
    authenticated_account: AuthenticatedAccount | None = None
    result_save_started = False
    preferences: dict[str, Any] = {
        "caret": "line",
        "text_size": "M",
        "live_stats": "full",
        "stop_on_error": False,
    }
    training_screen: ft.Column | None = None
    screen_host: ft.Container | None = None

    status_text = ft.Text(
        "Buscando texto em português…", size=14, color=MUTED, text_align=ft.TextAlign.CENTER
    )
    result_persist_status = ft.Text("", size=11, color=MUTED)
    target_view = ft.Text(
        "",
        size=25,
        font_family="JetBrains Mono",
        font_family_fallback=["Consolas", "monospace"],
        color="#767B88",
        max_lines=8,
    )
    timer_value = ft.Text("00:00", size=28, weight=ft.FontWeight.BOLD, color=TEXT)
    metric_values = {
        "net": ft.Text("0", size=30, weight=ft.FontWeight.BOLD, color=CYAN),
        "raw": ft.Text("0", size=30, weight=ft.FontWeight.BOLD, color=TEXT),
        "accuracy": ft.Text("0%", size=30, weight=ft.FontWeight.BOLD, color=TEXT),
        "errors": ft.Text("0", size=30, weight=ft.FontWeight.BOLD, color=TEXT),
        "corrected": ft.Text("0", size=30, weight=ft.FontWeight.BOLD, color=TEXT),
    }
    progress_bar = ft.ProgressBar(value=0, color=VIOLET, bgcolor=CARD_SOFT, bar_height=6)

    async def fetch_text() -> None:
        nonlocal session, text_record, result_shown, last_sample_at, session_id
        nonlocal result_save_started
        result_shown = False
        result_save_started = False
        result_persist_status.value = ""
        last_sample_at = None
        wpm_samples.clear()
        if screen_host is not None and training_screen is not None:
            screen_host.content = training_screen
            page.title = "TypeRush · Treino"
        text_record = {
            "id": None,
            "title": DIFFICULTY_TITLES.get(selected_difficulty, "Treino solo"),
            "content": text_generator(selected_difficulty).generate(),
            "language": "pt-BR",
            "difficulty": selected_difficulty,
        }
        session_id = uuid4()
        session = TypingSession(text_record["content"])
        target_view.spans = [ft.TextSpan(text=text_record["content"])]
        input_field.value = ""
        input_field.max_length = len(text_record["content"])
        input_field.disabled = False
        progress_bar.value = 0
        status_text.value = "Digite o texto exatamente como aparece acima."
        status_text.color = MUTED
        update_metrics(session.metrics(time.monotonic()), render_text=True)
        page.update()
        await input_field.focus()

    def update_metrics(metrics: TypingMetrics, *, render_text: bool = False) -> None:
        nonlocal result_shown, result_save_started
        timer_value.value = _format_time(metrics.elapsed_seconds)
        metric_values["net"].value = f"{metrics.net_wpm:.0f}"
        metric_values["raw"].value = f"{metrics.raw_wpm:.0f}"
        metric_values["accuracy"].value = f"{metrics.accuracy:.0f}%"
        metric_values["errors"].value = str(metrics.errors)
        metric_values["corrected"].value = str(metrics.corrected_errors)
        progress_bar.value = metrics.progress / 100
        if render_text and session is not None:
            _render_target(
                target_view,
                session,
                text_record["content"],
                caret_style=preferences.get("caret", "line"),
            )
        if metrics.completed:
            status_text.value = (
                f"Treino concluído · {metrics.net_wpm:.0f} WPM líquido · "
                f"{metrics.accuracy:.0f}% de precisão"
            )
            status_text.color = CYAN
            input_field.disabled = True
            if not result_shown:
                result_shown = True
                wpm_samples.append(metrics.net_wpm)
                if len(wpm_samples) > 32:
                    del wpm_samples[:-32]
                if screen_host is not None:
                    result_screen = TrainingResultScreen(
                        metrics,
                        text_title=(
                            text_record.get("title", "Treino solo")
                            if text_record
                            else "Treino solo"
                        ),
                        wpm_samples=wpm_samples,
                        on_replay=lambda: page.run_task(retry_same_text),
                        on_new_text=lambda: page.run_task(fetch_text),
                        persistence_status=result_persist_status,
                        # Sem conta não há painel; o visitante segue no treino.
                        on_exit=restore_dashboard if authenticated_account else None,
                    )
                    result_screen.show(page, screen_host)
                if authenticated_account is None:
                    result_persist_status.value = "Entre na conta para salvar este resultado."
                elif not result_save_started:
                    result_save_started = True
                    result_persist_status.value = "Salvando no histórico da sua conta…"
                    page.run_task(save_solo_session, metrics)

    def handle_input(event: ft.ControlEvent) -> None:
        nonlocal session
        if session is None:
            return
        new_value = event.control.value or ""
        old_value = session.typed_text
        common = 0
        while (
            common < min(len(old_value), len(new_value)) and old_value[common] == new_value[common]
        ):
            common += 1

        now = time.monotonic()
        for _ in old_value[common:]:
            session.backspace(now)
        for character in new_value[common:]:
            if character in "\b\r\n":
                continue
            if len(session.typed_text) >= len(session.target):
                break
            if (
                preferences.get("stop_on_error", False)
                and character != session.target[len(session.typed_text)]
            ):
                status_text.value = "Caractere incorreto. Corrija antes de continuar."
                status_text.color = "#F29A9A"
                break
            session.type_character(character, now)
            status_text.value = "Digite o texto exatamente como aparece acima."
            status_text.color = MUTED
            if session.completed_at is not None:
                break

        event.control.value = session.typed_text
        update_metrics(session.metrics(now), render_text=True)
        page.update()

    async def update_clock() -> None:
        nonlocal last_sample_at
        while True:
            if (
                session is not None
                and session.started_at is not None
                and session.completed_at is None
            ):
                now = time.monotonic()
                metrics = session.metrics(now)
                update_metrics(metrics)
                if not metrics.completed and (
                    last_sample_at is None or now - last_sample_at >= 1.0
                ):
                    wpm_samples.append(metrics.net_wpm)
                    last_sample_at = now
                    if len(wpm_samples) > 32:
                        del wpm_samples[:-32]
                try:
                    page.update()
                except RuntimeError:
                    return
            await asyncio.sleep(0.5)

    async def choose_difficulty(event: ft.ControlEvent) -> None:
        nonlocal selected_difficulty
        selected_difficulty = event.control.value or "medium"
        await fetch_text()

    difficulty = ft.Dropdown(
        value=selected_difficulty,
        label="Nível",
        width=180,
        options=[
            ft.DropdownOption(key="easy", text="Leve"),
            ft.DropdownOption(key="medium", text="Intermediário"),
            ft.DropdownOption(key="hard", text="Avançado"),
        ],
        on_select=choose_difficulty,
        color=TEXT,
        border_color="#393744",
        focused_border_color=VIOLET,
        bgcolor=CARD,
    )
    input_field = ft.TextField(
        value="",
        label="Sua digitação",
        hint_text="Comece a digitar aqui…",
        multiline=True,
        min_lines=2,
        max_lines=3,
        disabled=True,
        counter=ft.Container(height=0, width=0),
        on_change=handle_input,
        autocorrect=False,
        enable_suggestions=False,
        capitalization=ft.TextCapitalization.NONE,
        cursor_color=VIOLET,
        selection_color="#5B4A7A",
        border_color="#393744",
        focused_border_color=VIOLET,
        border_radius=14,
        bgcolor="#14131B",
        color=TEXT,
        text_style=ft.TextStyle(
            font_family="JetBrains Mono",
            font_family_fallback=["Consolas", "monospace"],
            size=18,
        ),
    )
    reload_button = ft.Button(
        content=ft.Text("Novo texto", color=TEXT),
        icon=ft.Icons.REFRESH,
        on_click=lambda _: page.run_task(fetch_text),
        bgcolor=CARD_SOFT,
        color=TEXT,
    )
    account_button = ft.Button(
        content=ft.Text("Entrar", color=TEXT),
        icon=ft.Icons.PERSON_OUTLINE,
        on_click=lambda _: page.run_task(open_account_or_dashboard),
        bgcolor=CARD_SOFT,
        color=TEXT,
    )
    logout_button = ft.Button(
        content=ft.Text("Sair", color=TEXT),
        icon=ft.Icons.LOGOUT,
        on_click=lambda _: page.run_task(log_out),
        bgcolor=CARD_SOFT,
        color=TEXT,
        visible=False,
    )
    settings_button = ft.Button(
        content=ft.Text("Ajustes", color=TEXT),
        icon=ft.Icons.SETTINGS_OUTLINED,
        on_click=lambda _: page.run_task(open_settings),
        bgcolor=CARD_SOFT,
        color=TEXT,
        visible=False,
    )

    def metric_item(label: str, value: ft.Text, note: str = "") -> ft.Container:
        return ft.Container(
            col={ft.ResponsiveRowBreakpoint.XS: 6, ft.ResponsiveRowBreakpoint.MD: 2},
            padding=ft.Padding.symmetric(horizontal=12, vertical=9),
            content=ft.Column(
                spacing=4,
                controls=[
                    ft.Text(label.upper(), size=10, weight=ft.FontWeight.BOLD, color=MUTED),
                    value,
                    ft.Text(note, size=10, color=MUTED),
                ],
            ),
        )

    metric_items = [
        metric_item("Tempo", timer_value),
        metric_item("WPM líquido", metric_values["net"], "ritmo correto"),
        metric_item("Precisão", metric_values["accuracy"], "acertos / teclas"),
        metric_item("Erros", metric_values["errors"]),
        metric_item("WPM bruto", metric_values["raw"], "teclas digitadas"),
        metric_item("Corrigidos", metric_values["corrected"], "com backspace"),
    ]
    metric_row = ft.ResponsiveRow(
        columns=12,
        spacing=8,
        run_spacing=8,
        controls=metric_items,
    )

    def apply_preferences(updated: dict[str, Any]) -> None:
        preferences.update(updated)
        size = {"S": 18, "M": 25, "L": 30, "XL": 34}.get(preferences.get("text_size", "M"), 25)
        target_view.size = size
        input_field.text_style = ft.TextStyle(
            font_family="JetBrains Mono",
            font_family_fallback=["Consolas", "monospace"],
            size={"S": 14, "M": 18, "L": 21, "XL": 24}.get(preferences.get("text_size", "M"), 18),
        )
        stats_mode = preferences.get("live_stats", "full")
        for index, item in enumerate(metric_items):
            item.visible = stats_mode == "full" or (stats_mode == "minimal" and index < 3)
        if session is not None and text_record is not None:
            _render_target(
                target_view,
                session,
                text_record["content"],
                caret_style=preferences.get("caret", "line"),
            )
        page.update()

    async def retry_same_text() -> None:
        nonlocal session, result_shown, last_sample_at, session_id, result_save_started
        if text_record is None:
            await fetch_text()
            return
        session = TypingSession(text_record["content"])
        session_id = uuid4()
        result_shown = False
        result_save_started = False
        result_persist_status.value = ""
        last_sample_at = None
        wpm_samples.clear()
        input_field.value = ""
        input_field.disabled = False
        progress_bar.value = 0
        status_text.value = "Digite o texto exatamente como aparece acima."
        status_text.color = MUTED
        if screen_host is not None:
            screen_host.content = training_screen
            page.title = "TypeRush · Treino"
        update_metrics(session.metrics(time.monotonic()), render_text=True)
        page.update()
        await input_field.focus()

    def restore_training() -> None:
        if screen_host is not None and training_screen is not None:
            page.padding = 24
            screen_host.content = training_screen
            page.title = "TypeRush · Treino"
            page.update()

    def restore_dashboard() -> None:
        if screen_host is None or authenticated_account is None:
            restore_training()
            return
        page.padding = 24
        dashboard = build_dashboard(
            authenticated_account.profile,
            on_practice=restore_training,
            on_rooms=lambda: page.run_task(open_rooms),
            on_settings=lambda: page.run_task(open_settings),
            on_logout=lambda: page.run_task(log_out),
            on_ranking=lambda: page.run_task(open_ranking),
            on_profile=lambda: page.run_task(open_profile),
        )
        screen_host.content = dashboard
        page.title = "TypeRush · Painel"
        page.update()
        page.run_task(refresh_dashboard, dashboard)

    async def refresh_dashboard(dashboard: ft.Column) -> None:
        if authenticated_account is None or screen_host is None:
            return
        account = authenticated_account
        # Histórico e posição no ranking chegam juntos (duas chamadas em paralelo).
        sessions_result, stats_result = await asyncio.gather(
            account_api.get_solo_sessions(account.access_token),
            StatsApi(account.access_token, API_URL).player_stats(),
            return_exceptions=True,
        )
        sessions = None if isinstance(sessions_result, BaseException) else sessions_result
        stats = {} if isinstance(stats_result, BaseException) else stats_result
        if authenticated_account is not account or screen_host.content is not dashboard:
            return
        screen_host.content = build_dashboard(
            account.profile,
            sessions=sessions,
            history_error=sessions is None,
            global_rank=stats.get("global_rank"),
            rank_loaded=True,
            on_practice=restore_training,
            on_rooms=lambda: page.run_task(open_rooms),
            on_settings=lambda: page.run_task(open_settings),
            on_logout=lambda: page.run_task(log_out),
            on_ranking=lambda: page.run_task(open_ranking),
            on_profile=lambda: page.run_task(open_profile),
        )
        page.update()

    async def open_account_or_dashboard() -> None:
        if authenticated_account is None:
            await open_account()
        else:
            restore_dashboard()

    async def open_account() -> None:
        if screen_host is None:
            return
        screen_host.content = build_auth_screen(
            page,
            auth_service,
            on_back=restore_training,
            on_authenticated=handle_authenticated,
        )
        page.update()

    async def open_settings() -> None:
        if screen_host is None or authenticated_account is None:
            return
        screen_host.content = build_settings_screen(
            page,
            authenticated_account.access_token,
            profile=authenticated_account.profile,
            on_back=restore_dashboard,
            on_practice=restore_training,
            on_rooms=lambda: page.run_task(open_rooms),
            on_ranking=lambda: page.run_task(open_ranking),
            on_profile=lambda: page.run_task(open_profile),
            on_preferences_changed=apply_preferences,
        )
        page.update()

    async def open_rooms() -> None:
        if screen_host is None or authenticated_account is None:
            await open_account()
            return
        screen_host.content = build_rooms_screen(
            page,
            screen_host,
            authenticated_account.access_token,
            authenticated_account.profile,
            on_back=restore_dashboard,
            on_practice=restore_training,
            on_settings=lambda: page.run_task(open_settings),
            on_ranking=lambda: page.run_task(open_ranking),
            on_profile=lambda: page.run_task(open_profile),
        )
        page.title = "TypeRush · Salas"
        page.update()

    def navigation() -> Navigation:
        return Navigation(
            on_home=restore_dashboard,
            on_practice=restore_training,
            on_rooms=lambda: page.run_task(open_rooms),
            on_ranking=lambda: page.run_task(open_ranking),
            on_profile=lambda: page.run_task(open_profile),
            on_settings=lambda: page.run_task(open_settings),
        )

    async def open_ranking(period: str = "all") -> None:
        if screen_host is None or authenticated_account is None:
            await open_account()
            return
        account = authenticated_account

        def ranking_screen(**state: Any) -> RankingScreen:
            return RankingScreen(
                account.profile,
                navigation(),
                period=period,
                on_period=lambda chosen: page.run_task(open_ranking, chosen),
                **state,
            )

        page.padding = 24
        loading = ranking_screen(entries=None)
        shown = loading.show(page, screen_host)
        page.update()
        try:
            entries = await StatsApi(account.access_token, API_URL).leaderboard(period=period)
        except RuntimeError as error:
            result = ranking_screen(entries=None, error=str(error))
        else:
            result = ranking_screen(entries=entries)
        if screen_host.content is shown and authenticated_account is account:
            result.show(page, screen_host)
            page.update()

    async def open_profile() -> None:
        if screen_host is None or authenticated_account is None:
            await open_account()
            return
        account = authenticated_account
        page.padding = 24
        shown = ProfileScreen(account.profile, navigation(), stats=None).show(page, screen_host)
        page.update()
        try:
            stats = await StatsApi(account.access_token, API_URL).player_stats()
        except RuntimeError as error:
            result = ProfileScreen(account.profile, navigation(), stats=None, error=str(error))
        else:
            result = ProfileScreen(account.profile, navigation(), stats=stats)
        if screen_host.content is shown and authenticated_account is account:
            result.show(page, screen_host)
            page.update()

    async def handle_authenticated(account: AuthenticatedAccount) -> None:
        nonlocal authenticated_account
        authenticated_account = account
        settings_button.visible = True
        account_button.content = ft.Text("Painel", color=TEXT)
        account_button.icon = ft.Icons.HOME_OUTLINED
        account_button.visible = True
        logout_button.visible = True
        status_text.value = f"Conectado como @{account.profile.get('username', 'jogador')}."
        status_text.color = CYAN
        # O painel abre na hora; as preferências chegam logo depois.
        restore_dashboard()
        try:
            saved_preferences = await account_api.get_settings(account.access_token)
        except RuntimeError:
            return
        apply_preferences(saved_preferences)

    async def save_solo_session(metrics: TypingMetrics) -> None:
        if authenticated_account is None or text_record is None or session_id is None:
            return
        payload = {
            "id": str(session_id),
            "text_id": text_record.get("id"),
            "text_title": text_record.get("title"),
            "language": text_record["language"],
            "difficulty": text_record["difficulty"],
            "net_wpm": round(metrics.net_wpm, 2),
            "raw_wpm": round(metrics.raw_wpm, 2),
            "accuracy": round(metrics.accuracy, 2),
            "elapsed_seconds": round(metrics.elapsed_seconds, 3),
            "errors": metrics.errors,
            "corrected_errors": metrics.corrected_errors,
            "characters_typed": metrics.characters_typed,
        }
        try:
            await account_api.save_solo_session(authenticated_account.access_token, payload)
        except RuntimeError as error:
            result_persist_status.value = str(error)
            result_persist_status.color = "#F29A9A"
        else:
            result_persist_status.value = "Resultado salvo no histórico da sua conta."
            result_persist_status.color = CYAN
        page.update()

    async def log_out() -> None:
        nonlocal authenticated_account
        if authenticated_account is None:
            return
        try:
            await auth_service.sign_out()
        finally:
            authenticated_account = None
            account_button.content = ft.Text("Entrar", color=TEXT)
            account_button.icon = ft.Icons.PERSON_OUTLINE
            account_button.visible = True
            logout_button.visible = False
            settings_button.visible = False
            status_text.value = "Você saiu da sua conta."
            status_text.color = MUTED
            apply_preferences(
                {
                    "caret": "line",
                    "text_size": "M",
                    "live_stats": "full",
                    "stop_on_error": False,
                }
            )
            restore_training()
            page.update()

    training_screen = ft.Column(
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
                            ft.ResponsiveRowBreakpoint.MD: 5,
                        },
                        content=ft.Row(
                            spacing=12,
                            controls=[
                                ft.Text(
                                    "TypeRush",
                                    size=20,
                                    weight=ft.FontWeight.BOLD,
                                    color=TEXT,
                                ),
                                ft.Container(width=5, height=5, bgcolor=CYAN, border_radius=5),
                                ft.Container(
                                    padding=ft.Padding.symmetric(horizontal=9, vertical=5),
                                    border=ft.Border.all(1, "#292B35"),
                                    border_radius=7,
                                    content=ft.Text(
                                        "TREINO SOLO",
                                        size=9,
                                        color=MUTED,
                                        weight=ft.FontWeight.BOLD,
                                    ),
                                ),
                            ],
                        ),
                    ),
                    ft.Container(
                        col={
                            ft.ResponsiveRowBreakpoint.XS: 12,
                            ft.ResponsiveRowBreakpoint.MD: 7,
                        },
                        content=ft.Row(
                            wrap=True,
                            spacing=10,
                            alignment=ft.MainAxisAlignment.END,
                            controls=[
                                difficulty,
                                reload_button,
                                account_button,
                                settings_button,
                                logout_button,
                            ],
                        ),
                    ),
                ],
            ),
            ft.Container(
                padding=ft.Padding.symmetric(horizontal=8, vertical=5),
                border=ft.Border.only(
                    top=ft.BorderSide(1, "#292B35"),
                    bottom=ft.BorderSide(1, "#292B35"),
                ),
                content=metric_row,
            ),
            ft.Container(
                padding=ft.Padding.symmetric(horizontal=28, vertical=26),
                border=ft.Border.all(1, "#20222B"),
                border_radius=18,
                bgcolor=CARD,
                content=ft.Column(
                    spacing=18,
                    controls=[
                        ft.Row(
                            wrap=True,
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            controls=[
                                ft.Text(
                                    "TEXTO DO TREINO",
                                    size=11,
                                    weight=ft.FontWeight.BOLD,
                                    color=MUTED,
                                ),
                                ft.Text(
                                    "PORTUGUÊS · BR",
                                    size=10,
                                    weight=ft.FontWeight.BOLD,
                                    color=CYAN,
                                ),
                            ],
                        ),
                        target_view,
                        ft.Container(height=1, bgcolor="#252731"),
                        ft.ResponsiveRow(
                            columns=12,
                            controls=[
                                ft.Container(
                                    col=12,
                                    content=input_field,
                                ),
                            ],
                        ),
                        ft.ResponsiveRow(
                            columns=12,
                            spacing=12,
                            controls=[
                                ft.Container(
                                    col={
                                        ft.ResponsiveRowBreakpoint.XS: 12,
                                        ft.ResponsiveRowBreakpoint.MD: 8,
                                    },
                                    content=progress_bar,
                                ),
                                ft.Container(
                                    col={
                                        ft.ResponsiveRowBreakpoint.XS: 12,
                                        ft.ResponsiveRowBreakpoint.MD: 4,
                                    },
                                    content=status_text,
                                ),
                            ],
                        ),
                    ],
                ),
            ),
        ],
    )
    screen_host = ft.Container(expand=True, content=training_screen)
    page.add(screen_host)
    page.run_task(update_clock)
    page.run_task(fetch_text)


def _render_target(
    view: ft.Text,
    session: TypingSession,
    target: str,
    *,
    caret_style: str = "line",
) -> None:
    typed = session.typed_text
    spans: list[ft.TextSpan] = []
    if typed:
        correct_end = 0
        while correct_end < len(typed) and typed[correct_end] == target[correct_end]:
            correct_end += 1
        if correct_end:
            spans.append(
                ft.TextSpan(
                    text=target[:correct_end],
                    style=ft.TextStyle(color=CYAN, weight=ft.FontWeight.BOLD),
                )
            )
        wrong_end = len(typed)
        if wrong_end > correct_end:
            spans.append(
                ft.TextSpan(
                    text=target[correct_end:wrong_end],
                    style=ft.TextStyle(color="#F29A9A", bgcolor="#48272D"),
                )
            )
    spans.extend(caret_renderer(caret_style).render(target[len(typed) :], "#777481"))
    view.spans = spans


def _format_time(seconds: float) -> str:
    total = int(seconds)
    minutes, remaining = divmod(total, 60)
    return f"{minutes:02d}:{remaining:02d}"
