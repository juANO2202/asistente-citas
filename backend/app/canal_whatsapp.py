"""Canal de WhatsApp: el webhook de Meta y la atención de cada mensaje entrante.

Meta exige una respuesta rápida y reintenta si no la recibe. Por eso el webhook solo verifica la
firma, anota cada mensaje (el id evita atenderlo dos veces) y devuelve 200; la IA responde después,
en segundo plano.
"""

import hmac
import json
import logging
import re
import threading
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import PlainTextResponse

from app.atencion import atender
from app.config import settings
from app.main_deps import ClienteWhatsAppDep, RepoDep
from app.negocio import Negocio
from app.repositorio import ConflictoConversacion, Repositorio
from app.whatsapp import (
    ClienteWhatsApp,
    Entrante,
    ErrorEnvio,
    enviar_mensaje,
    firma_valida,
    leer_entrantes,
    leer_estados,
)

log = logging.getLogger("whatsapp")
router = APIRouter(prefix="/whatsapp", tags=["whatsapp"])

CUERPO_MAX = 1_000_000  # un aviso real pesa unos pocos KB
MENSAJE_MAX = 1000  # igual que el chat web

SOLO_TEXTO = "Por ahora solo puedo leer mensajes de texto. ¿Me cuentas por escrito qué necesitas?"
DISCULPA = "Disculpa, tuve un problema para responderte. ¿Puedes escribirme de nuevo en un momento?"

# Dos mensajes seguidos del mismo contacto se atienden uno tras otro, no a la vez: si no, ambos
# leerían el mismo historial y la IA contestaría dos veces sobre lo mismo.
_CANDADOS = [threading.Lock() for _ in range(64)]


def _candado(slug: str, contacto: str) -> threading.Lock:
    return _CANDADOS[hash((slug, contacto)) % len(_CANDADOS)]


@router.get("/webhook", response_class=PlainTextResponse)
def verificar(
    modo: Annotated[str | None, Query(alias="hub.mode")] = None,
    token: Annotated[str | None, Query(alias="hub.verify_token")] = None,
    desafio: Annotated[str | None, Query(alias="hub.challenge", max_length=64)] = None,
) -> str:
    """Meta llama aquí una vez, al registrar el webhook, y espera recibir el desafío de vuelta."""
    esperado = settings.whatsapp_verify_token
    if not esperado:
        raise HTTPException(status_code=503, detail="WhatsApp no está configurado")
    if modo != "subscribe" or not token or not hmac.compare_digest(token, esperado):
        raise HTTPException(status_code=403, detail="Token de verificación inválido")
    if not desafio or not re.fullmatch(r"[\w-]+", desafio):
        raise HTTPException(status_code=400, detail="Falta el desafío")
    return desafio


def _aceptar(repo: Repositorio, payload: object) -> list[tuple[Negocio, Entrante]]:
    """Anota los mensajes nuevos y devuelve los que hay que atender."""
    por_atender: list[tuple[Negocio, Entrante]] = []
    desde = datetime.now(UTC) - timedelta(minutes=settings.whatsapp_max_minutos)
    for entrante in leer_entrantes(payload):
        negocio = repo.negocio_de_whatsapp(entrante.phone_number_id)
        if negocio is None:
            log.warning("Mensaje para un número sin negocio: %s", entrante.phone_number_id)
            continue
        if not repo.registrar_recibido(entrante.mensaje_id, negocio.slug, entrante.de):
            continue  # Meta reintentó un aviso que ya teníamos
        if repo.recibidos_desde(negocio.slug, entrante.de, desde) > settings.whatsapp_max_mensajes:
            repo.cerrar_recibido(entrante.mensaje_id, "descartado", "Demasiados mensajes seguidos")
            log.warning("Contacto %s de %s supera el tope de mensajes", entrante.de, negocio.slug)
            continue
        por_atender.append((negocio, entrante))
    return por_atender


@router.post("/webhook")
async def recibir(
    peticion: Request,
    tareas: BackgroundTasks,
    repo: RepoDep,
    cliente: ClienteWhatsAppDep,
) -> dict[str, str]:
    if not settings.whatsapp_app_secret:
        raise HTTPException(status_code=503, detail="WhatsApp no está configurado")
    cuerpo = await peticion.body()
    if len(cuerpo) > CUERPO_MAX:
        raise HTTPException(status_code=413, detail="Aviso demasiado grande")
    # La firma se calcula sobre los bytes exactos que mandó Meta: se comprueba antes de leer nada.
    if not firma_valida(
        cuerpo, peticion.headers.get("x-hub-signature-256"), settings.whatsapp_app_secret
    ):
        raise HTTPException(status_code=403, detail="Firma inválida")
    try:
        payload = json.loads(cuerpo)
    except ValueError:
        raise HTTPException(status_code=400, detail="El cuerpo no es JSON") from None

    for estado, codigo, titulo in leer_estados(payload):
        if estado == "failed":
            log.warning("WhatsApp no pudo entregar un mensaje (código %s): %s", codigo, titulo)
        else:
            log.info("Estado de un mensaje enviado: %s", estado)

    for negocio, entrante in await run_in_threadpool(_aceptar, repo, payload):
        tareas.add_task(atender_entrante, repo, cliente, negocio, entrante)
    return {"estado": "ok"}


def atender_entrante(
    repo: Repositorio, cliente: ClienteWhatsApp, negocio: Negocio, entrante: Entrante
) -> None:
    """Responde un mensaje. Nunca lanza: corre en segundo plano y Meta ya recibió su 200."""
    try:
        with _candado(negocio.slug, entrante.de):
            respuesta = _responder(repo, negocio, entrante)
        if respuesta:
            enviar_mensaje(cliente, entrante.phone_number_id, entrante.de, respuesta)
        repo.cerrar_recibido(entrante.mensaje_id, "procesado")
    except ErrorEnvio as error:
        # La respuesta quedó guardada en la conversación pero el cliente no la recibió.
        log.warning("No se entregó la respuesta a %s: %s", entrante.de, error)
        repo.cerrar_recibido(entrante.mensaje_id, "fallido", str(error))
    except Exception as error:
        log.exception("Falló la atención de un mensaje de WhatsApp")
        repo.cerrar_recibido(entrante.mensaje_id, "fallido", f"{type(error).__name__}: {error}")
        try:
            enviar_mensaje(cliente, entrante.phone_number_id, entrante.de, DISCULPA)
        except ErrorEnvio:
            pass


def _responder(repo: Repositorio, negocio: Negocio, entrante: Entrante) -> str:
    texto = (entrante.texto or "").strip()[:MENSAJE_MAX]
    if not texto:
        return SOLO_TEXTO
    ventana = timedelta(hours=settings.whatsapp_ventana_horas)
    conversacion = repo.conversacion_de_contacto(negocio.slug, entrante.de, ventana)
    cargada = repo.cargar_conversacion(negocio.slug, conversacion) if conversacion else None
    sesion_id = conversacion if cargada is not None else str(uuid4())
    try:
        respuesta, _ = atender(
            repo,
            negocio,
            sesion_id,
            cargada,
            texto,
            canal="whatsapp",
            contacto=entrante.de,
            contacto_nombre=entrante.nombre,
        )
    except ConflictoConversacion:
        # Alguien del personal escribió justo ahora: no se vuelve a llamar a la IA (sus
        # herramientas ya pudieron agendar algo). El cliente puede repetir su mensaje.
        raise RuntimeError("La conversación cambió mientras se respondía") from None
    return respuesta
