"""Piezas de la WhatsApp Cloud API: firma del webhook, lectura de mensajes, formato y envío."""

import hashlib
import hmac
import logging
import re
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from app.config import settings

log = logging.getLogger("whatsapp")

# El límite de WhatsApp para un mensaje de texto es de unos 4000 caracteres; se corta por debajo.
LIMITE_TEXTO = 4000
_NUMERO = re.compile(r"\d{6,20}")


class ErrorEnvio(Exception):
    """No se pudo entregar un mensaje por WhatsApp. El texto se puede mostrar al personal."""


def firma_valida(cuerpo: bytes, cabecera: str | None, secreto: str) -> bool:
    """Comprueba `X-Hub-Signature-256`: HMAC-SHA256 del cuerpo exacto con el secreto de la app.

    Sin secreto configurado nada es válido: un webhook sin firma nunca se acepta.
    """
    if not secreto or not cabecera or not cabecera.startswith("sha256="):
        return False
    esperada = hmac.new(secreto.encode(), cuerpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperada, cabecera.removeprefix("sha256="))


@dataclass(frozen=True)
class Entrante:
    phone_number_id: str  # el número del negocio que recibió el mensaje (id de Meta)
    mensaje_id: str  # wamid: único por mensaje
    de: str  # número del cliente, solo dígitos
    nombre: str | None  # nombre de perfil de WhatsApp
    tipo: str
    texto: str | None  # None si no es un mensaje de texto (foto, audio, ubicación...)


def _texto_de(mensaje: dict[str, Any]) -> str | None:
    tipo = mensaje.get("type")
    if tipo == "text":
        return _cadena(mensaje.get("text"), "body")
    if tipo == "button":
        return _cadena(mensaje.get("button"), "text")
    if tipo == "interactive":
        interactivo = mensaje.get("interactive")
        if isinstance(interactivo, dict):
            for clave in ("button_reply", "list_reply"):
                if (texto := _cadena(interactivo.get(clave), "title")) is not None:
                    return texto
    return None


def _cadena(objeto: Any, clave: str) -> str | None:
    valor = objeto.get(clave) if isinstance(objeto, dict) else None
    return valor if isinstance(valor, str) and valor.strip() else None


def leer_estados(payload: Any) -> list[tuple[str, int | None, str | None]]:
    """Los avisos de entrega de Meta: (estado, código de error, título). Sin números ni textos.

    Meta confirma cada envío con `sent`, `delivered` o `failed`; saber por qué falló es lo único
    que explica un mensaje aceptado que nunca llega al cliente.
    """
    estados: list[tuple[str, int | None, str | None]] = []
    entradas = payload.get("entry") if isinstance(payload, dict) else None
    for entrada in entradas if isinstance(entradas, list) else []:
        cambios = entrada.get("changes") if isinstance(entrada, dict) else None
        for cambio in cambios if isinstance(cambios, list) else []:
            valor = cambio.get("value") if isinstance(cambio, dict) else None
            lista = valor.get("statuses") if isinstance(valor, dict) else None
            for estado in lista if isinstance(lista, list) else []:
                if not isinstance(estado, dict) or not isinstance(estado.get("status"), str):
                    continue
                errores = estado.get("errors")
                error = errores[0] if isinstance(errores, list) and errores else {}
                error = error if isinstance(error, dict) else {}
                codigo, titulo = error.get("code"), error.get("title")
                estados.append(
                    (
                        estado["status"][:20],
                        codigo if isinstance(codigo, int) else None,
                        titulo[:120] if isinstance(titulo, str) else None,
                    )
                )
    return estados


def leer_entrantes(payload: Any) -> list[Entrante]:
    """Los mensajes de un aviso de Meta. Lo que no tenga la forma esperada se descarta."""
    entrantes: list[Entrante] = []
    entradas = payload.get("entry") if isinstance(payload, dict) else None
    for entrada in entradas if isinstance(entradas, list) else []:
        cambios = entrada.get("changes") if isinstance(entrada, dict) else None
        for cambio in cambios if isinstance(cambios, list) else []:
            valor = cambio.get("value") if isinstance(cambio, dict) else None
            if not isinstance(valor, dict):
                continue
            metadatos = valor.get("metadata")
            numero_id = metadatos.get("phone_number_id") if isinstance(metadatos, dict) else None
            if not isinstance(numero_id, str) or not numero_id:
                continue
            nombres = {
                c.get("wa_id"): _cadena(c.get("profile"), "name")
                for c in valor.get("contacts") or []
                if isinstance(c, dict)
            }
            for mensaje in valor.get("messages") or []:
                if not isinstance(mensaje, dict):
                    continue
                mensaje_id, de = mensaje.get("id"), mensaje.get("from")
                # Los avisos de estado (entregado, leído...) no traen `messages`: no llegan aquí.
                if not isinstance(mensaje_id, str) or not mensaje_id:
                    continue
                if not isinstance(de, str) or not _NUMERO.fullmatch(de):
                    continue
                entrantes.append(
                    Entrante(
                        phone_number_id=numero_id,
                        mensaje_id=mensaje_id,
                        de=de,
                        nombre=nombres.get(de),
                        tipo=str(mensaje.get("type") or ""),
                        texto=_texto_de(mensaje),
                    )
                )
    return entrantes


def a_formato_whatsapp(texto: str) -> str:
    """WhatsApp marca la negrita con un asterisco y no entiende encabezados de Markdown."""
    texto = re.sub(r"\*\*(.+?)\*\*", r"*\1*", texto, flags=re.DOTALL)
    texto = re.sub(r"^#{1,6}\s*(.+)$", r"*\1*", texto, flags=re.MULTILINE)
    return texto.strip()


def dividir(texto: str, limite: int = LIMITE_TEXTO) -> list[str]:
    """Parte un texto largo en mensajes de hasta `limite`, cortando donde se pueda en blanco."""
    partes: list[str] = []
    resto = texto.strip()
    while len(resto) > limite:
        corte = max(resto.rfind("\n", 0, limite), resto.rfind(" ", 0, limite))
        if corte < limite // 2:
            corte = limite
        partes.append(resto[:corte].rstrip())
        resto = resto[corte:].lstrip()
    return [*partes, resto] if resto else partes


class ClienteWhatsApp(Protocol):
    def enviar_texto(self, phone_number_id: str, destino: str, texto: str) -> None: ...

    def enviar_plantilla(
        self,
        phone_number_id: str,
        destino: str,
        plantilla: str,
        idioma: str,
        variables: list[str],
    ) -> None: ...


def limpiar_variable(valor: str, maximo: int = 60) -> str:
    """Meta rechaza las variables de una plantilla con saltos de línea, tabuladores o muchos
    espacios seguidos, y un nombre de perfil puede traer de todo."""
    return " ".join(valor.split())[:maximo] or "cliente"


def enviar_mensaje(
    cliente: ClienteWhatsApp, phone_number_id: str, destino: str, texto: str
) -> None:
    """Da formato, parte si hace falta y envía. Lanza ErrorEnvio si algo falla."""
    for parte in dividir(a_formato_whatsapp(texto)):
        cliente.enviar_texto(phone_number_id, destino, parte)


# Códigos de error de Meta que conviene explicar con claridad.
_ERRORES_CONOCIDOS = {
    131047: "Pasaron más de 24 horas desde el último mensaje del cliente: WhatsApp no deja "
    "escribirle hasta que él vuelva a escribir.",
    131026: "Ese número no puede recibir mensajes de WhatsApp.",
    132001: "Meta no encuentra la plantilla: revisa su nombre e idioma en la configuración y que "
    "esté aprobada.",
    132000: "La plantilla espera otra cantidad de variables que las que se envían.",
    132012: "Las variables no tienen el formato que pide la plantilla.",
    132015: "Meta tiene la plantilla en pausa por su calidad: crea otra o espera a que se reactive.",
    132016: "Meta deshabilitó la plantilla: crea una nueva y aprueba su texto.",
}


class ClienteMeta:
    """Envía mensajes con la Cloud API de Meta."""

    def __init__(self, http: httpx.Client | None = None):
        self._http = http or httpx.Client(timeout=10)

    def enviar_texto(self, phone_number_id: str, destino: str, texto: str) -> None:
        self._enviar(
            phone_number_id,
            {
                "messaging_product": "whatsapp",
                "to": destino,
                "type": "text",
                "text": {"body": texto, "preview_url": False},
            },
        )

    def enviar_plantilla(
        self,
        phone_number_id: str,
        destino: str,
        plantilla: str,
        idioma: str,
        variables: list[str],
    ) -> None:
        """Un mensaje de plantilla: la única forma de escribirle a alguien pasadas las 24 h."""
        cuerpo = {"type": "body", "parameters": [{"type": "text", "text": v} for v in variables]}
        self._enviar(
            phone_number_id,
            {
                "messaging_product": "whatsapp",
                "to": destino,
                "type": "template",
                "template": {
                    "name": plantilla,
                    "language": {"code": idioma},
                    "components": [cuerpo] if variables else [],
                },
            },
        )

    def _enviar(self, phone_number_id: str, cuerpo: dict) -> None:
        if not settings.whatsapp_access_token:
            raise ErrorEnvio("WhatsApp no está configurado: falta el token de acceso.")
        url = f"{settings.whatsapp_graph_url}/{settings.whatsapp_api_version}/{phone_number_id}/messages"
        try:
            respuesta = self._http.post(
                url,
                headers={"Authorization": f"Bearer {settings.whatsapp_access_token}"},
                json=cuerpo,
            )
        except httpx.HTTPError as error:
            log.warning("No se pudo contactar a WhatsApp: %s", type(error).__name__)
            raise ErrorEnvio("No se pudo contactar a WhatsApp. Inténtalo de nuevo.") from None
        if respuesta.is_success:
            return
        codigo, detalle = None, None
        try:
            falla = respuesta.json().get("error", {})
            codigo, detalle = falla.get("code"), falla.get("message")
        except ValueError:
            pass
        log.warning(
            "WhatsApp rechazó el mensaje (HTTP %s, código %s)", respuesta.status_code, codigo
        )
        if codigo in _ERRORES_CONOCIDOS:
            raise ErrorEnvio(_ERRORES_CONOCIDOS[codigo])
        raise ErrorEnvio(
            f"WhatsApp no aceptó el mensaje: {str(detalle or respuesta.status_code)[:150]}"
        )


class ClienteConsola:
    """Para desarrollo sin cuenta de Meta: escribe en el registro lo que se enviaría."""

    def enviar_texto(self, phone_number_id: str, destino: str, texto: str) -> None:
        log.warning("[whatsapp-consola] %s -> %s: %s", phone_number_id, destino, texto)

    def enviar_plantilla(
        self,
        phone_number_id: str,
        destino: str,
        plantilla: str,
        idioma: str,
        variables: list[str],
    ) -> None:
        log.warning(
            "[whatsapp-consola] %s -> %s: plantilla %s (%s) %s",
            phone_number_id,
            destino,
            plantilla,
            idioma,
            variables,
        )


def crear_cliente() -> ClienteWhatsApp:
    # El modo consola solo existe en desarrollo: en producción siempre se envía de verdad.
    if settings.whatsapp_envio == "consola" and settings.entorno == "desarrollo":
        return ClienteConsola()
    return ClienteMeta()
