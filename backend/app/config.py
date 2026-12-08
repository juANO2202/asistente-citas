from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    anthropic_api_key: str = ""
    # Haiku: rápido y barato para atención al cliente. Sonnet para casos complejos.
    modelo_agente: str = "claude-haiku-5-5"
    max_tokens: int = 1024
    max_pasos_agente: int = 6


settings = Settings()
