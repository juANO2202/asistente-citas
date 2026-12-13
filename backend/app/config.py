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

    # "produccion" por defecto: las cuentas de demostración solo existen si el entorno es
    # "desarrollo" (se fija en backend/.env) y la cookie de sesión exige HTTPS en producción.
    entorno: Literal["desarrollo", "produccion"] = "produccion"
    origenes_permitidos: list[str] = ["http://localhost:3000"]
    sesion_horas: int = 12
    max_intentos_login: int = 5
    bloqueo_login_minutos: int = 15

    # WhatsApp Cloud API (Meta). Sin `whatsapp_app_secret` y `whatsapp_verify_token` el webhook
    # queda desactivado. El token de acceso es de un usuario del sistema de Meta; nunca va en la base.
    whatsapp_verify_token: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_access_token: str = ""
    whatsapp_api_version: str = "v23.0"
    whatsapp_graph_url: str = "https://graph.facebook.com"
    # "meta": envía de verdad. "consola": solo escribe en el registro (únicamente en desarrollo).
    whatsapp_envio: Literal["meta", "consola"] = "meta"
    # Una conversación de WhatsApp sigue abierta mientras haya actividad en esta ventana (y la
    # ventana de 24 h de WhatsApp para responder con mensajes libres coincide con ella).
    whatsapp_ventana_horas: int = 24
    # Tope por contacto: cada mensaje cuesta una llamada a la IA.
    whatsapp_max_mensajes: int = 20
    whatsapp_max_minutos: int = 10

    max_tokens: int = 1024
    max_pasos_agente: int = 6


settings = Settings()
