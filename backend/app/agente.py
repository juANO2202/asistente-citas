"""Agente de atención: bucle de tool calling independiente del proveedor de IA."""

from datetime import date, datetime
from typing import Any

from app.config import settings
from app.negocio import INFO_DEMO, Agenda, Cita
from app.proveedores import obtener_proveedor
from app.proveedores.base import Proveedor, Resultado

HERRAMIENTAS: list[dict[str, Any]] = [
    {
        "name": "consultar_info_negocio",
        "description": "Devuelve horarios, dirección, servicios, precios y formas de pago del negocio.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "ver_disponibilidad",
        "description": "Lista las horas libres para una fecha.",
        "parameters": {
            "type": "object",
            "properties": {"fecha": {"type": "string", "description": "AAAA-MM-DD"}},
            "required": ["fecha"],
        },
    },
    {
        "name": "agendar_cita",
        "description": "Agenda una cita. Usar solo cuando el cliente confirmó fecha, hora y datos.",
        "parameters": {
            "type": "object",
            "properties": {
                "nombre": {"type": "string"},
                "telefono": {"type": "string"},
                "fecha": {"type": "string", "description": "AAAA-MM-DD"},
                "hora": {"type": "string", "description": "HH:MM"},
                "motivo": {"type": "string"},
            },
            "required": ["nombre", "telefono", "fecha", "hora", "motivo"],
        },
    },
]

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def _prompt_sistema() -> str:
    hoy = date.today()
    return (
        "Eres el asistente virtual de un consultorio odontológico. Atiendes por chat.\n"
        "Reglas:\n"
        "- Responde en español, breve y amable.\n"
        "- Para precios, horarios o servicios usa SIEMPRE la herramienta; nunca inventes datos.\n"
        "- Antes de agendar, confirma con el cliente fecha, hora, nombre, teléfono y motivo.\n"
        "- No des consejos médicos ni diagnósticos: ofrece una cita con el odontólogo.\n"
        "- Si no puedes ayudar o el cliente pide hablar con una persona, indica que lo "
        "derivarás con el personal.\n"
        f"Hoy es {DIAS[hoy.weekday()]} {hoy.isoformat()}."
    )


def ejecutar_herramienta(nombre: str, args: dict[str, Any], agenda: Agenda) -> str:
    if nombre == "consultar_info_negocio":
        return INFO_DEMO
    if nombre == "ver_disponibilidad":
        try:
            dia = datetime.strptime(args["fecha"], "%Y-%m-%d").date()
        except (KeyError, ValueError):
            return "Fecha inválida. Usa el formato AAAA-MM-DD."
        if dia < date.today():
            return "Esa fecha ya pasó."
        libres = agenda.horas_libres(args["fecha"], dia.weekday())
        return ", ".join(libres) if libres else "No hay horas disponibles ese día."
    if nombre == "agendar_cita":
        try:
            cita = Cita(**args)
        except TypeError:
            return "Faltan datos para agendar. Pide nombre, teléfono, fecha, hora y motivo."
        return (
            "Cita agendada." if agenda.agendar(cita) else "Esa hora ya está ocupada. Ofrece otra."
        )
    return f"Herramienta desconocida: {nombre}"


def responder(
    historial: list[dict[str, Any]], agenda: Agenda, proveedor: Proveedor | None = None
) -> str:
    """Recibe el historial neutral, ejecuta herramientas si hace falta y devuelve el texto final.

    Agrega al historial los turnos intermedios para mantener la sesión.
    """
    proveedor = proveedor or obtener_proveedor()

    for _ in range(settings.max_pasos_agente):
        resp = proveedor.generar(_prompt_sistema(), historial, HERRAMIENTAS)
        historial.append(
            {
                "rol": "asistente",
                "texto": resp.texto,
                "llamadas": resp.llamadas,
                "crudo": resp.crudo,
            }
        )
        if not resp.llamadas:
            return resp.texto

        historial.append(
            {
                "rol": "herramienta",
                "resultados": [
                    Resultado(c.id, c.nombre, ejecutar_herramienta(c.nombre, c.args, agenda))
                    for c in resp.llamadas
                ],
            }
        )

    return "Disculpa, no pude completar la solicitud. Te derivo con el personal."
