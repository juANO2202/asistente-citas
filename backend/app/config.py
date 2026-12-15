import re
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
    # Solo en desarrollo: también se aceptan las páginas abiertas por la IP de la PC en la red
    # local (para probar desde el celular). En producción solo vale `origenes_permitidos`.
    origenes_red_local: bool = True
    sesion_horas: int = 12
    max_intentos_login: int = 5
    bloqueo_login_minutos: int = 15

    # WhatsApp Cloud API (Meta). Sin `whatsapp_app_secret` y `whatsapp_verify_token` el webhook
    # queda desactivado. El token de acceso es de un usuario del sistema de Meta; nunca va en la base.
    whatsapp_verify_token: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_access_token: str = ""
    whatsapp_api_version: str = "v27.0"
    whatsapp_graph_url: str = "https://graph.facebook.com"
    # "meta": envía de verdad. "consola": solo escribe en el registro (únicamente en desarrollo).
    whatsapp_envio: Literal["meta", "consola"] = "meta"
    # Una conversación de WhatsApp sigue abierta mientras haya actividad en esta ventana (y la
    # ventana de 24 h de WhatsApp para responder con mensajes libres coincide con ella).
    whatsapp_ventana_horas: int = 24
    # Plantilla aprobada en Meta para volver a escribirle a un cliente pasadas las 24 h. Debe tener
    # dos variables en el cuerpo: {{1}} el nombre del cliente y {{2}} el nombre del negocio.
    # Vacía = el personal no puede reabrir conversaciones cerradas.
    whatsapp_plantilla_reabrir: str = ""
    whatsapp_plantilla_idioma: str = "es"
    # Tope por contacto: cada mensaje cuesta una llamada a la IA.
    whatsapp_max_mensajes: int = 20
    whatsapp_max_minutos: int = 10

    max_tokens: int = 1024
    max_pasos_agente: int = 6


settings = Settings()

# Direcciones de red local (192.168.x.x, 10.x.x.x, 172.16-31.x.x) con el puerto del frontend.
ORIGEN_RED_LOCAL = (
    r"http://(192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}):3000"
)


def origenes_en_red_local() -> bool:
    return settings.entorno == "desarrollo" and settings.origenes_red_local


def origen_permitido(origen: str) -> bool:
    """¿Puede una página de este origen llamar a la API con la cookie de sesión?"""
    if origen in settings.origenes_permitidos:
        return True
    return origenes_en_red_local() and re.fullmatch(ORIGEN_RED_LOCAL, origen) is not None
