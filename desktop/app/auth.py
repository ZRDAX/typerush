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

BACKGROUND = "#0B0D12"
CARD = "#13151C"
CARD_SOFT = "#101116"
TEXT = "#F2F3F7"
MUTED = "#898D9A"
VIOLET = "#9471FF"
CYAN = "#42CAD4"
FAINT = "#555967"
MOCK_RESET_CODE = "123456"
# Hidden from the UI until they work for real: unfinished options confuse players.
PASSWORD_RESET_AVAILABLE = False
OAUTH_AVAILABLE = False
# Contas entram só com usuário e senha. O Supabase Auth exige um e-mail, então o
# app monta um endereço interno com este domínio, que nunca recebe mensagens.
USERNAME_EMAIL_DOMAIN = "players.typerush.app"
USERNAME_PATTERN = r"[A-Za-z0-9_]{3,30}"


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
        client = self._get_client()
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
        client = self._get_client()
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
        async with httpx.AsyncClient(timeout=60.0) as api:
            headers = {"Authorization": f"Bearer {token}"}
            response = await api.get(f"{API_URL}/api/v1/users/me", headers=headers)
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


def build_auth_screen(
    page: ft.Page,
    service: DesktopAuthService,
    *,
    on_back: Callable[[], None],
    on_authenticated: Callable[[AuthenticatedAccount], Awaitable[None]],
) -> ft.ResponsiveRow:
    is_registering = False
    is_resetting = False
    reset_code_sent = False
    is_submitting = False
    page.padding = 0

    field_bg = "#191B20"
    field_border = "#292B32"

    def text_field(*, password: bool = False) -> ft.TextField:
        return ft.TextField(
            password=password,
            can_reveal_password=password,
            autocorrect=False,
            enable_suggestions=False,
            capitalization=ft.TextCapitalization.NONE,
            text_size=11,
            height=40,
            border_color=field_border,
            focused_border_color=VIOLET,
            bgcolor=field_bg,
            color=TEXT,
            cursor_color=CYAN,
            border_radius=6,
            content_padding=ft.Padding.symmetric(horizontal=11, vertical=9),
        )

    email_field = text_field()
    email_field.keyboard_type = ft.KeyboardType.EMAIL
    email_field.hint_text = "Digite seu e-mail"
    email_field.visible = False
    username_field = text_field()
    username_field.hint_text = "Digite seu nome de usuário"
    display_name_field = text_field()
    display_name_field.hint_text = "Como devemos chamar você?"
    display_name_field.visible = False
    password_field = text_field(password=True)
    password_field.hint_text = "Digite sua senha"
    confirm_field = text_field(password=True)
    confirm_field.hint_text = "Confirme sua senha"
    confirm_field.visible = False
    recovery_token_field = text_field()
    recovery_token_field.hint_text = "Código de verificação"
    recovery_token_field.max_length = len(MOCK_RESET_CODE)
    recovery_token_field.visible = False
    new_password_field = text_field(password=True)
    new_password_field.hint_text = "Nova senha (mínimo de 8 caracteres)"
    new_password_field.visible = False
    new_password_confirm_field = text_field(password=True)
    new_password_confirm_field.hint_text = "Confirme a nova senha"
    new_password_confirm_field.visible = False

    status = ft.Text("", size=10, color=MUTED, selectable=True)
    title_text = ft.Text("Bem-vindo de volta.", size=27, weight=ft.FontWeight.BOLD, color=TEXT)
    subtitle_text = ft.Text(
        "Seu histórico de treinos está esperando por você.", size=10, color=MUTED
    )
    submit_button = ft.Button(
        content=ft.Text("Entrar", size=11, color=TEXT, weight=ft.FontWeight.BOLD),
        bgcolor=VIOLET,
        color=TEXT,
        height=40,
        expand=True,
    )
    switch_prompt = ft.Text("Novo no TypeRush?", size=11, color=MUTED)
    switch_button = ft.TextButton(
        content=ft.Text("Criar conta", size=11, color=VIOLET, weight=ft.FontWeight.BOLD)
    )
    reset_button = ft.TextButton(
        content=ft.Text("Esqueceu a senha?", size=8, color=VIOLET),
        visible=PASSWORD_RESET_AVAILABLE,
    )

    email_label = ft.Text("E-mail", size=8, color=TEXT, weight=ft.FontWeight.BOLD, visible=False)
    username_label = ft.Text("Nome de usuário", size=8, color=TEXT, weight=ft.FontWeight.BOLD)
    display_name_label = ft.Text(
        "Nome de exibição", size=8, color=TEXT, weight=ft.FontWeight.BOLD, visible=False
    )
    password_label = ft.Text("Senha", size=8, color=TEXT, weight=ft.FontWeight.BOLD)
    confirm_label = ft.Text(
        "Confirmar senha", size=8, color=TEXT, weight=ft.FontWeight.BOLD, visible=False
    )

    def set_mode(register: bool, *, resetting: bool = False) -> None:
        nonlocal is_registering, is_resetting, reset_code_sent
        is_registering = register
        is_resetting = resetting
        reset_code_sent = False
        if resetting:
            title_text.value = "Redefinir senha."
            subtitle_text.value = "Informe seu e-mail para receber um código de recuperação."
            submit_label = "Enviar código"
            switch_label = "Voltar para o login"
            switch_prompt.value = ""
        elif register:
            title_text.value = "Crie sua conta."
            subtitle_text.value = "Salve seu progresso e dispute corridas com amigos."
            submit_label = "Criar conta"
            switch_label = "Entrar"
            switch_prompt.value = "Já tem conta?"
        else:
            title_text.value = "Bem-vindo de volta."
            subtitle_text.value = "Seu histórico de treinos está esperando por você."
            submit_label = "Entrar"
            switch_label = "Criar conta"
            switch_prompt.value = "Novo no TypeRush?"
        username_field.visible = not resetting
        username_label.visible = not resetting
        username_field.hint_text = (
            "3 a 30 letras, números ou _" if register else "Digite seu nome de usuário"
        )
        email_field.visible = resetting
        email_label.visible = resetting
        display_name_field.visible = register and not resetting
        display_name_label.visible = register and not resetting
        confirm_field.visible = register and not resetting
        confirm_label.visible = register and not resetting
        recovery_token_field.visible = False
        new_password_field.visible = False
        new_password_confirm_field.visible = False
        password_field.visible = not resetting
        password_label.visible = not resetting
        reset_button.visible = PASSWORD_RESET_AVAILABLE and not register and not resetting
        switch_button.visible = True
        provider_row.visible = OAUTH_AVAILABLE and not resetting
        provider_buttons.visible = OAUTH_AVAILABLE and not resetting
        submit_button.content = ft.Text(
            submit_label,
            size=11,
            color=TEXT,
            weight=ft.FontWeight.BOLD,
        )
        switch_button.content = ft.Text(
            switch_label, size=11, color=VIOLET, weight=ft.FontWeight.BOLD
        )
        status.value = ""
        page.update()

    async def submit(_: ft.ControlEvent) -> None:
        nonlocal is_submitting, reset_code_sent
        if is_submitting:
            return
        email = (email_field.value or "").strip()
        username = (username_field.value or "").strip()
        password = password_field.value or ""
        if is_resetting and "@" not in email:
            status.value = "Digite um e-mail válido."
            status.color = "#F29A9A"
            page.update()
            return
        if not is_resetting and not username:
            status.value = "Digite seu nome de usuário."
            status.color = "#F29A9A"
            page.update()
            return
        if not password and not is_resetting:
            status.value = "Digite sua senha."
            status.color = "#F29A9A"
            page.update()
            return

        if is_registering:
            display_name = (display_name_field.value or "").strip() or username
            if len(display_name) > 60:
                status.value = "O nome de exibição deve ter até 60 caracteres."
                status.color = "#F29A9A"
                page.update()
                return
            if not re.fullmatch(USERNAME_PATTERN, username):
                status.value = "Use de 3 a 30 letras, números ou underline no nome de usuário."
                status.color = "#F29A9A"
                page.update()
                return
            if len(password) < 8:
                status.value = "Use uma senha com pelo menos 8 caracteres."
                status.color = "#F29A9A"
                page.update()
                return
            if password != (confirm_field.value or ""):
                status.value = "As senhas não coincidem."
                status.color = "#F29A9A"
                page.update()
                return

        is_submitting = True
        submit_button.disabled = True
        submit_button.content = ft.Text(
            "Criando sua conta…"
            if is_registering
            else "Enviando código…"
            if is_resetting and not reset_code_sent
            else "Atualizando senha…"
            if is_resetting
            else "Entrando…",
            size=11,
            color=TEXT,
        )
        status.value = ""
        page.update()
        try:
            if is_resetting:
                if not reset_code_sent:
                    reset_code_sent = True
                    recovery_token_field.visible = True
                    new_password_field.visible = True
                    new_password_confirm_field.visible = True
                    submit_button.content = ft.Text(
                        "Redefinir senha", size=11, color=TEXT, weight=ft.FontWeight.BOLD
                    )
                    status.value = (
                        f"Modo de demonstração: use o código {MOCK_RESET_CODE}. "
                        "Nenhum e-mail é enviado e a senha não é alterada."
                    )
                    status.color = CYAN
                else:
                    recovery_token = (recovery_token_field.value or "").strip()
                    new_password = new_password_field.value or ""
                    if recovery_token != MOCK_RESET_CODE:
                        status.value = "Código inválido. Use o código exibido acima."
                        status.color = "#F29A9A"
                        return
                    if len(new_password) < 8:
                        status.value = "Use uma senha com pelo menos 8 caracteres."
                        status.color = "#F29A9A"
                        return
                    if new_password != (new_password_confirm_field.value or ""):
                        status.value = "As senhas não coincidem."
                        status.color = "#F29A9A"
                        return
                    set_mode(False)
                    password_field.value = ""
                    status.value = "Simulação concluída. A senha não foi gravada na conta Supabase."
                    status.color = CYAN
                return
            if is_registering:
                account = await service.sign_up(
                    username=username,
                    display_name=display_name,
                    password=password,
                )
                if account is None:
                    status.value = "Conta criada. Entre com seu nome de usuário e senha."
                    status.color = CYAN
                else:
                    await on_authenticated(account)
                return
            account = await service.sign_in(username, password)
            await on_authenticated(account)
        except Exception as error:  # Never display tokens or private auth data.
            status.value = _auth_error_message(error)
            status.color = "#F29A9A"
        finally:
            is_submitting = False
            submit_button.disabled = False
            submit_button.content = ft.Text(
                "Criar conta"
                if is_registering
                else "Redefinir senha"
                if is_resetting and reset_code_sent
                else "Enviar código"
                if is_resetting
                else "Entrar",
                size=11,
                color=TEXT,
                weight=ft.FontWeight.BOLD,
            )
            page.update()

    async def show_reset_note(_: ft.ControlEvent) -> None:
        set_mode(False, resetting=True)

    def show_provider_note(provider: str) -> None:
        status.value = f"O login com {provider} ainda não está configurado no Supabase local."
        status.color = MUTED
        page.update()

    submit_button.on_click = submit
    switch_button.on_click = lambda _: set_mode(not is_registering if not is_resetting else False)
    reset_button.on_click = show_reset_note

    brand = ft.Row(
        spacing=0,
        controls=[
            ft.Text("Type", size=16, color=TEXT, weight=ft.FontWeight.BOLD),
            ft.Text("Rush", size=16, color=VIOLET, weight=ft.FontWeight.BOLD),
            ft.Text("_", size=16, color=CYAN, weight=ft.FontWeight.BOLD),
        ],
    )
    password_heading = ft.Row(
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        controls=[password_label, reset_button],
    )
    form = ft.Column(
        spacing=9,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[
            title_text,
            subtitle_text,
            ft.Container(height=4),
            username_label,
            username_field,
            display_name_label,
            display_name_field,
            email_label,
            email_field,
            password_heading,
            password_field,
            recovery_token_field,
            new_password_field,
            new_password_confirm_field,
            confirm_label,
            confirm_field,
            status,
            submit_button,
            ft.Row(
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=2,
                controls=[switch_prompt, switch_button],
            ),
            provider_row := ft.Row(
                visible=OAUTH_AVAILABLE,
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(expand=True, height=1, bgcolor=field_border),
                    ft.Text("ou continue com", size=8, color=FAINT),
                    ft.Container(expand=True, height=1, bgcolor=field_border),
                ],
            ),
            provider_buttons := ft.Row(
                visible=OAUTH_AVAILABLE,
                spacing=7,
                controls=[
                    ft.Button(
                        content=ft.Text("Google", size=9, color=TEXT),
                        bgcolor=field_bg,
                        color=TEXT,
                        expand=True,
                        height=35,
                        on_click=lambda _: show_provider_note("Google"),
                    ),
                    ft.Button(
                        content=ft.Text("Discord", size=9, color=TEXT),
                        bgcolor=field_bg,
                        color=TEXT,
                        expand=True,
                        height=35,
                        on_click=lambda _: show_provider_note("Discord"),
                    ),
                ],
            ),
        ],
    )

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
