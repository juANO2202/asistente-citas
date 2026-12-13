"""Atender un mensaje de un cliente: lo comparten el chat web y WhatsApp."""

from typing import Any

from app.agente import responder
from app.negocio import Negocio
from app.repositorio import Repositorio

AVISO_DERIVADA = (
    "Tu conversación ya está con el personal del negocio. Te responderán en cuanto puedan."
)

Cargada = tuple[list[dict[str, Any]], bool]


def atender(
    repo: Repositorio,
    negocio: Negocio,
    sesion_id: str,
    cargada: Cargada | None,
    mensaje: str,
    *,
    canal: str = "web",
    contacto: str | None = None,
    contacto_nombre: str | None = None,
) -> tuple[str, bool]:
    """Guarda el mensaje del cliente y la respuesta. Devuelve (texto, derivada).

    `cargada` es lo que devolvió `repo.cargar_conversacion` (None si la conversación es nueva).
    Lanza ConflictoConversacion si otra petición escribió en la conversación mientras tanto.
    El texto es vacío cuando una persona ya atiende y no hace falta avisar nada.
    """
    historial, ya_derivada = cargada or ([], False)
    previos = len(historial)
    historial.append({"rol": "usuario", "texto": mensaje})

    motivos: list[str] = []
    if ya_derivada:
        # Con una persona a cargo el asistente calla: se guarda el mensaje. Solo se avisa si
        # nadie del personal ha escrito aún; si ya hay una persona conversando, no hace falta.
        atendida = any(t["rol"] == "persona" for t in historial)
        texto = "" if atendida else AVISO_DERIVADA
        if texto:
            historial.append({"rol": "asistente", "texto": texto, "llamadas": [], "crudo": None})
    else:
        texto = responder(
            historial,
            repo.agenda(negocio.slug),
            negocio,
            derivar=motivos.append,
            canal=canal,
            telefono=contacto,
        )

    repo.guardar_turnos(
        negocio.slug,
        sesion_id,
        historial[previos:],
        previos,
        motivos[0] if motivos else None,
        canal=canal,
        contacto=contacto,
        contacto_nombre=contacto_nombre,
    )
    return texto, ya_derivada or bool(motivos)
