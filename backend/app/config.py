from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Gemini (plan gratuito) para desarrollo y demos; Claude para producción.
    proveedor_ia: Literal["gemini", "claude"] = "gemini"

    gemini_api_key: str = ""
    modelo_gemini: str = "gemini-3.5-flash-lite"

    anthropic_api_key: str = ""
    # Haiku: rápido y barato para atención al cliente. Sonnet para casos complejos.
    modelo_claude: str = "claude-haiku-5-5"

    # Coincide con docker-compose.yml.
    database_url: str = "postgresql+psycopg://citas:citas@localhost:5432/citas"

    max_tokens: int = 1024
    max_pasos_agente: int = 6


settings = Settings()
