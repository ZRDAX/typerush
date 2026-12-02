"""Endereço da API do TypeRush usado por todas as telas do aplicativo.

A ordem de prioridade é:
1. variável de ambiente ``TYPERUSH_API_URL``;
2. linha ``TYPERUSH_API_URL=...`` nos arquivos ``.env`` ou ``.env.supabase``;
3. servidor local ``http://127.0.0.1:8001``.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict

LOCAL_API_URL = "http://127.0.0.1:8001"


class DesktopApiSettings(BaseSettings):
    typerush_api_url: str = ""

    model_config = SettingsConfigDict(
        env_file=(".env", ".env.supabase"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def api_url(self) -> str:
        return (self.typerush_api_url.strip() or LOCAL_API_URL).rstrip("/")


def is_local(api_url: str) -> bool:
    return "://127.0.0.1" in api_url or "://localhost" in api_url


API_URL = DesktopApiSettings().api_url
