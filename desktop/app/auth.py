from __future__ import annotations

import asyncio
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import flet as ft
import httpx
from pydantic_settings import BaseSettings, SettingsConfigDict

from desktop.app.api_config import API_URL
from desktop.app.services.http import WAKE_UP_SECONDS, shared_client, wake_up_server

BACKGROUND = "#0B0D12"
CARD = "#13151C"
CARD_SOFT = "#101116"
TEXT = "#F2F3F7"
MUTED = "#898D9A"
VIOLET = "#9471FF"
CYAN = "#42CAD4"
FAINT = "#555967"
ERROR = "#F29A9A"
GOOD = "#69D4A3"
# Contas entram só com usuário e senha. O Supabase Auth exige um e-mail, então o
# app monta um endereço interno com este domínio, que nunca recebe mensagens.
USERNAME_EMAIL_DOMAIN = "players.typerush.app"
USERNAME_PATTERN = r"[A-Za-z0-9_]{3,30}"
# Depois disso o login avisa que o servidor está acordando.
SLOW_SECONDS = 4.0


class DesktopAuthSettings(BaseSettings):
    supabase_url: str = ""
    supabase_anon_key: str = ""

    model_config = SettingsConfigDict(
        env_file=(".env", ".env.supabase"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@dataclass(frozen=True)
class AuthenticatedAccount:
    profile: dict[str, Any]
    access_token: str = field(repr=False)


class DesktopAuthService:
    """Supabase Auth client for the desktop app and its authenticated API calls."""

    def __init__(self, settings: DesktopAuthSettings | None = None) -> None:
        config = settings or DesktopAuthSettings()
        self.url = self._desktop_url(config.supabase_url)
        self.anon_key = config.supabase_anon_key
        self._client: Any = None

    @staticmethod
    def _desktop_url(url: str) -> str:
        if not url:
            return ""
        parsed = urlsplit(url)
        if parsed.hostname == "host.docker.internal":
            host = "127.0.0.1"
            netloc = f"{host}:{parsed.port}" if parsed.port else host
            return urlunsplit((parsed.scheme, netloc, parsed.path, parsed.query, parsed.fragment))
        return url.rstrip("/")

    def _get_client(self) -> Any:
        if not self.url or not self.anon_key:
            raise RuntimeError("Supabase não está configurado. Confira o arquivo .env.supabase.")
        if self._client is None:
            from supabase import create_client

            self._client = create_client(self.url, self.anon_key)
        return self._client

    async def prepare(self) -> None:
        """Adianta o que o login precisa: carregar o SDK e acordar o servidor.

        Roda em segundo plano assim que o app abre, então a espera do servidor
        gratuito acontece enquanto o jogador digita usuário e senha.
        """
        try:
            await asyncio.to_thread(self._get_client)
        except Exception:  # Sem Supabase configurado o login mostra o erro depois.
            pass
        await wake_up_server(API_URL)

    @staticmethod
    def login_email(identifier: str) -> str:
        """E-mail usado no Supabase Auth para um nome de usuário.

        Contas antigas, criadas com e-mail de verdade, ainda entram digitando o e-mail.
        """
        identifier = identifier.strip()
        if "@" in identifier:
            return identifier
        return f"{identifier.lower()}@{USERNAME_EMAIL_DOMAIN}"

    async def sign_in(self, identifier: str, password: str) -> AuthenticatedAccount:
        client = await asyncio.to_thread(self._get_client)
        response = await asyncio.to_thread(
            client.auth.sign_in_with_password,
            {"email": self.login_email(identifier), "password": password},
        )
        return await self._finish_auth(response, client, username_hint=None, display_name=None)

    async def sign_up(
        self,
        *,
        username: str,
        display_name: str,
        password: str,
    ) -> AuthenticatedAccount | None:
        client = await asyncio.to_thread(self._get_client)
        response = await asyncio.to_thread(
            client.auth.sign_up,
            {
                "email": self.login_email(username),
                "password": password,
                "options": {"data": {"username": username, "display_name": display_name}},
            },
        )
        if response.session is None:
            return None
        return await self._finish_auth(
            response,
            client,
            username_hint=username,
            display_name=display_name,
        )

    async def sign_out(self) -> None:
        if self._client is not None:
            client, self._client = self._client, None
            await asyncio.to_thread(client.auth.sign_out)

    async def _finish_auth(
        self,
        response: Any,
        client: Any,
        *,
        username_hint: str | None,
        display_name: str | None,
    ) -> AuthenticatedAccount:
        session = response.session
        user = response.user
        if session is None or user is None or not session.access_token:
            raise RuntimeError("A autenticação não retornou uma sessão válida.")

        token = session.access_token
        # O servidor gratuito pode estar acordando: a primeira resposta leva até 1 minuto.
        api = shared_client()
        headers = {"Authorization": f"Bearer {token}"}
        response = await api.get(
            f"{API_URL}/api/v1/users/me", headers=headers, timeout=WAKE_UP_SECONDS
        )
        if response.status_code == 404:
            profile = await self._create_profile(
                api,
                headers,
                user,
                username_hint=username_hint,
                display_name=display_name,
            )
        else:
            response.raise_for_status()
            profile = response.json()

        # Keep the authenticated SDK client in memory for this app session.
        self._client = client
        return AuthenticatedAccount(profile=profile, access_token=token)

    async def _create_profile(
        self,
        client: httpx.AsyncClient,
        headers: dict[str, str],
        user: Any,
        *,
        username_hint: str | None,
        display_name: str | None,
    ) -> dict[str, Any]:
        metadata = user.user_metadata or {}
        proposed = username_hint or metadata.get("username")
        if not proposed:
            email_prefix = (user.email or "player").split("@", maxsplit=1)[0]
            clean_prefix = re.sub(r"[^A-Za-z0-9_]", "_", email_prefix).strip("_") or "player"
            proposed = f"{clean_prefix[:22]}_{str(user.id).replace('-', '')[:6]}"
        name = display_name or metadata.get("display_name") or proposed
        response = await client.post(
            f"{API_URL}/api/v1/users/me",
            headers=headers,
            json={"username": proposed, "display_name": name},
        )
        if response.status_code == 409:
            # A parallel signup may have created the profile after our initial GET.
            existing = await client.get(f"{API_URL}/api/v1/users/me", headers=headers)
            if existing.is_success:
                return existing.json()
            fallback_username = f"{proposed[:22]}_{str(user.id).replace('-', '')[:6]}"
            response = await client.post(
                f"{API_URL}/api/v1/users/me",
                headers=headers,
                json={"username": fallback_username, "display_name": name},
            )
            if response.status_code == 409:
                existing = await client.get(f"{API_URL}/api/v1/users/me", headers=headers)
                if existing.is_success:
                    return existing.json()
                raise RuntimeError("Não foi possível reservar um nome de usuário para este perfil.")
        response.raise_for_status()
        return response.json()


def _auth_error_message(error: Exception) -> str:
    message = str(getattr(error, "message", error)).lower()
    if "invalid login credentials" in message:
        return "Usuário ou senha incorretos. Confira os dados e tente novamente."
    if "already registered" in message or "user already exists" in message:
        return "Este nome de usuário já está em uso. Escolha outro ou entre na sua conta."
    if "password" in message and ("weak" in message or "least" in message or "length" in message):
        return "A senha não atende ao requisito de segurança do Supabase."
    if "email" in message and ("invalid" in message or "format" in message):
        return "Nome de usuário inválido. Use de 3 a 30 letras, números ou _."
    if "connect" in message or "timeout" in message or "temporarily" in message:
        return "Não foi possível conectar ao servidor. Confira a internet e tente novamente."
    if isinstance(error, httpx.HTTPStatusError):
        return (
            "A sessão foi criada, mas a API não conseguiu carregar o perfil. "
            "Confira se a API está ativa."
        )
    if isinstance(error, RuntimeError):
        return str(error)
    return "Não foi possível concluir a autenticação. Tente novamente."


def password_strength(password: str) -> tuple[int, str, str]:
    """Força da senha para o medidor do cadastro: (0 a 4, nome, explicação)."""
    if not password:
        return 0, "", ""
    traits = []
    score = 0
    if len(password) >= 8:
        score += 1
    if len(password) >= 12:
        score += 1
    if re.search(r"[a-z]", password) and re.search(r"[A-Z]", password):
        score += 1
        traits.append("maiúsculas e minúsculas")
    if re.search(r"\d", password):
        score += 1
        traits.append("número")
    if re.search(r"[^A-Za-z0-9]", password):
        score += 1
        traits.append("símbolo")
    score = min(score, 4) if len(password) >= 8 else 0
    name = ("Fraca", "Fraca", "Razoável", "Boa", "Forte")[score]
    details = ", ".join([f"{len(password)} caracteres", *traits])
    return score, name, details


def build_auth_screen(
    page: ft.Page,
    service: DesktopAuthService,
    *,
    on_back: Callable[[], None],
    on_authenticated: Callable[[AuthenticatedAccount], Awaitable[None]],
) -> ft.ResponsiveRow:
    is_registering = False
    is_submitting = False
    page.padding = 0

    field_bg = "#191B20"
    field_border = "#292B32"

    def text_field(hint: str, *, password: bool = False) -> ft.TextField:
        return ft.TextField(
            hint_text=hint,
            password=password,
            can_reveal_password=password,
            autocorrect=False,
            enable_suggestions=False,
            capitalization=ft.TextCapitalization.NONE,
            text_size=11,
            border_color=field_border,
            focused_border_color=VIOLET,
            bgcolor=field_bg,
            color=TEXT,
            cursor_color=CYAN,
            border_radius=6,
            content_padding=ft.Padding.symmetric(horizontal=11, vertical=9),
            error_style=ft.TextStyle(size=9, color=ERROR),
        )

    def label(text: str) -> ft.Text:
        return ft.Text(text, size=8, color=TEXT, weight=ft.FontWeight.BOLD)

    username_field = text_field("Digite seu nome de usuário")
    display_name_field = text_field("Como devemos chamar você?")
    password_field = text_field("Digite sua senha", password=True)
    confirm_field = text_field("Confirme sua senha", password=True)
    fields = (username_field, display_name_field, password_field, confirm_field)
    display_name_label = label("Nome de exibição")
    confirm_label = label("Confirmar senha")

    # Medidor de força da senha (só no cadastro), como no mockup.
    strength_bars = [
        ft.Container(expand=True, height=3, border_radius=2, bgcolor="#262832") for _ in range(4)
    ]
    strength_text = ft.Text("", size=9, color=MUTED)
    strength = ft.Column(
        spacing=5,
        visible=False,
        controls=[ft.Row(spacing=4, controls=strength_bars), strength_text],
    )

    # Erro geral do servidor, numa faixa acima do formulário.
    banner_text = ft.Text("", size=10, color=ERROR)
    banner = ft.Container(
        visible=False,
        padding=10,
        border_radius=6,
        bgcolor="#2A1719",
        border=ft.Border.all(1, "#5A2A2E"),
        content=banner_text,
    )
    status = ft.Text("", size=10, color=CYAN, visible=False)

    title_text = ft.Text("Bem-vindo de volta.", size=27, weight=ft.FontWeight.BOLD, color=TEXT)
    subtitle_text = ft.Text(
        "Seu histórico de treinos está esperando por você.", size=10, color=MUTED
    )
    submit_button = ft.Button(bgcolor=VIOLET, color=TEXT, height=40, expand=True)
    switch_prompt = ft.Text("Novo no TypeRush?", size=11, color=MUTED)
    switch_button = ft.TextButton()

    def button_text(text: str) -> ft.Text:
        return ft.Text(text, size=11, color=TEXT, weight=ft.FontWeight.BOLD)

    def clear_feedback() -> None:
        for control in fields:
            control.error = None
        banner.visible = False
        status.visible = False

    def update_strength(_: ft.ControlEvent | None = None) -> None:
        score, name, details = password_strength(password_field.value or "")
        color = (ERROR, ERROR, "#E7C35A", GOOD, GOOD)[score]
        for index, bar in enumerate(strength_bars):
            bar.bgcolor = color if index < score else "#262832"
        strength_text.spans = (
            [
                ft.TextSpan("Força: ", style=ft.TextStyle(color=MUTED)),
                ft.TextSpan(name, style=ft.TextStyle(color=color, weight=ft.FontWeight.BOLD)),
                ft.TextSpan(f" · {details}", style=ft.TextStyle(color=MUTED)),
            ]
            if name
            else []
        )
        password_field.error = None
        check_confirm()

    def check_confirm(_: ft.ControlEvent | None = None) -> None:
        typed = confirm_field.value or ""
        if is_registering and typed and typed != (password_field.value or ""):
            confirm_field.error = "As senhas não coincidem"
        else:
            confirm_field.error = None
        page.update()

    def clear_error(event: ft.ControlEvent) -> None:
        if event.control.error:
            event.control.error = None
            page.update()

    username_field.on_change = clear_error
    display_name_field.on_change = clear_error
    password_field.on_change = update_strength
    confirm_field.on_change = check_confirm

    def set_mode(register: bool) -> None:
        nonlocal is_registering
        is_registering = register
        if register:
            title_text.value = "Crie sua conta."
            subtitle_text.value = "Grátis. Seu primeiro treino já coloca você no ranking."
            submit_button.content = button_text("Criar conta")
            switch_prompt.value = "Já tem conta?"
            switch_button.content = button_text("Entrar")
        else:
            title_text.value = "Bem-vindo de volta."
            subtitle_text.value = "Seu histórico de treinos está esperando por você."
            submit_button.content = button_text("Entrar")
            switch_prompt.value = "Novo no TypeRush?"
            switch_button.content = button_text("Criar conta")
        switch_button.content.color = VIOLET
        username_field.hint_text = (
            "3 a 30 letras, números ou _" if register else "Digite seu nome de usuário"
        )
        for control in (display_name_label, display_name_field, confirm_label, confirm_field):
            control.visible = register
        strength.visible = register
        clear_feedback()
        update_strength()

    def validate(username: str, display_name: str, password: str) -> bool:
        """Marca o erro embaixo de cada campo; devolve True se está tudo certo."""
        if not username:
            username_field.error = "Digite seu nome de usuário"
        elif is_registering and not re.fullmatch(USERNAME_PATTERN, username):
            username_field.error = "Use de 3 a 30 letras, números ou _"
        if is_registering and len(display_name) > 60:
            display_name_field.error = "Use até 60 caracteres"
        if not password:
            password_field.error = "Digite sua senha"
        elif is_registering and len(password) < 8:
            password_field.error = "Use pelo menos 8 caracteres"
        if is_registering and password != (confirm_field.value or ""):
            confirm_field.error = "As senhas não coincidem"
        return not any(control.error for control in fields)

    async def submit(_: ft.ControlEvent) -> None:
        nonlocal is_submitting
        if is_submitting:
            return
        clear_feedback()
        username = (username_field.value or "").strip()
        password = password_field.value or ""
        display_name = (display_name_field.value or "").strip() or username
        if not validate(username, display_name, password):
            if is_registering:
                banner_text.value = (
                    "Não foi possível criar sua conta. Corrija os campos destacados."
                )
                banner.visible = True
            page.update()
            return

        is_submitting = True
        submit_button.disabled = True
        submit_button.content = ft.Row(
            tight=True,
            spacing=8,
            controls=[
                ft.ProgressRing(width=12, height=12, stroke_width=2, color=TEXT),
                button_text("Criando sua conta…" if is_registering else "Entrando…"),
            ],
        )
        page.update()

        async def warn_if_slow() -> None:
            # Passou de alguns segundos: quase sempre é o servidor gratuito acordando.
            await asyncio.sleep(SLOW_SECONDS)
            if not is_submitting:
                return
            status.value = "Acordando o servidor… o primeiro acesso do dia pode levar até 1 minuto."
            status.visible = True
            page.update()

        slow_warning = asyncio.create_task(warn_if_slow())
        try:
            if is_registering:
                account = await service.sign_up(
                    username=username, display_name=display_name, password=password
                )
                if account is None:
                    status.value = "Conta criada. Entre com seu nome de usuário e senha."
                    status.visible = True
                else:
                    await on_authenticated(account)
                return
            account = await service.sign_in(username, password)
            await on_authenticated(account)
        except Exception as error:  # Never display tokens or private auth data.
            message = _auth_error_message(error)
            if "nome de usuário já está em uso" in message:
                username_field.error = f"Já existe. Tente {username}_ ou {username}.br"
                banner_text.value = (
                    "Não foi possível criar sua conta. Corrija os campos destacados."
                )
            else:
                banner_text.value = message
            banner.visible = True
        finally:
            slow_warning.cancel()
            if status.value and status.value.startswith("Acordando"):
                status.visible = False
            is_submitting = False
            submit_button.disabled = False
            submit_button.content = button_text("Criar conta" if is_registering else "Entrar")
            page.update()

    submit_button.on_click = submit
    switch_button.on_click = lambda _: set_mode(not is_registering)

    brand = ft.Row(
        spacing=0,
        controls=[
            ft.Text("Type", size=16, color=TEXT, weight=ft.FontWeight.BOLD),
            ft.Text("Rush", size=16, color=VIOLET, weight=ft.FontWeight.BOLD),
            ft.Text("_", size=16, color=CYAN, weight=ft.FontWeight.BOLD),
        ],
    )
    form = ft.Column(
        spacing=7,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[
            title_text,
            subtitle_text,
            ft.Container(height=4),
            banner,
            label("Nome de usuário"),
            username_field,
            display_name_label,
            display_name_field,
            label("Senha"),
            password_field,
            strength,
            confirm_label,
            confirm_field,
            status,
            ft.Container(height=4),
            submit_button,
            ft.Row(
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=2,
                controls=[switch_prompt, switch_button],
            ),
        ],
    )
    set_mode(False)

    chart_rows = [
        (0.82, "164"),
        (0.64, "131"),
        (0.47, "122"),
        (0.34, "97"),
        (0.22, "78"),
        (0.12, "54"),
    ]
    chart = ft.Column(
        spacing=12,
        controls=[
            ft.Row(
                spacing=12,
                controls=[
                    ft.Text(f"0{index}", size=8, color=FAINT, width=20),
                    ft.ProgressBar(
                        value=value,
                        expand=True,
                        color=CYAN if index == 2 else "#30323A",
                        bgcolor="#15171C",
                        bar_height=2,
                    ),
                    ft.Text(score, size=8, color=CYAN if index == 2 else FAINT, width=28),
                ],
            )
            for index, (value, score) in enumerate(chart_rows, start=1)
        ],
    )
    showcase_copy = ft.Text(
        spans=[
            ft.TextSpan("Digitar é uma habilidade. ", style=ft.TextStyle(color=CYAN)),
            ft.TextSpan("Cada corrida é um teste. ", style=ft.TextStyle(color=TEXT)),
            ft.TextSpan("Cada melhora é progresso.", style=ft.TextStyle(color="#555A66")),
        ],
        size=21,
        font_family="JetBrains Mono",
        font_family_fallback=["Consolas", "monospace"],
        max_lines=4,
    )
    showcase = ft.Column(
        alignment=ft.MainAxisAlignment.CENTER,
        spacing=38,
        controls=[chart, showcase_copy],
    )

    left_panel = ft.Container(
        col={
            ft.ResponsiveRowBreakpoint.XS: 12,
            ft.ResponsiveRowBreakpoint.MD: 6,
            ft.ResponsiveRowBreakpoint.LG: 5,
        },
        padding=ft.Padding.only(left=52, right=52, top=30, bottom=24),
        bgcolor="#101114",
        border=ft.Border.only(right=ft.BorderSide(1, "#1D1F25")),
        content=ft.Column(
            expand=True,
            spacing=0,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                brand,
                ft.Container(expand=True),
                form,
                ft.Container(expand=True),
                ft.Row(
                    alignment=ft.MainAxisAlignment.END,
                    controls=[
                        ft.TextButton(
                            content=ft.Text("Continuar como visitante", size=8, color=MUTED),
                            on_click=lambda _: on_back(),
                        ),
                    ],
                ),
            ],
        ),
    )
    right_panel = ft.Container(
        col={
            ft.ResponsiveRowBreakpoint.XS: 12,
            ft.ResponsiveRowBreakpoint.MD: 6,
            ft.ResponsiveRowBreakpoint.LG: 7,
        },
        padding=ft.Padding.symmetric(horizontal=72, vertical=44),
        bgcolor="#0C0D0F",
        content=showcase,
    )
    return ft.ResponsiveRow(
        expand=True,
        columns=12,
        spacing=0,
        run_spacing=0,
        controls=[left_panel, right_panel],
    )
