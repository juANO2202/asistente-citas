"""Agente de atención: bucle de tool calling independiente del proveedor de IA."""

from datetime import date, datetime
from typing import Any

from app.config import settings
from app.negocio import AgendaPuerto, Cita, Negocio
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

# Debe coincidir con los largos de las columnas de `citas` (app/modelos.py).
LIMITES_CITA = {"nombre": 120, "telefono": 30, "motivo": 300}

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def _prompt_sistema(negocio: Negocio) -> str:
    hoy = date.today()
    reglas = [
        "Responde en español, breve y amable.",
        "Para precios, horarios o servicios usa SIEMPRE la herramienta; nunca inventes datos.",
        "Antes de agendar, confirma con el cliente fecha, hora, nombre, teléfono y motivo.",
        (
            "Si no puedes ayudar o el cliente pide hablar con una persona, indica que lo "
            "derivarás con el personal."
        ),
    ]
    if negocio.reglas_extra:
        reglas.append(negocio.reglas_extra)
    return (
        f"Eres el asistente virtual de {negocio.nombre}, {negocio.descripcion_asistente}. "
        "Atiendes por chat.\nReglas:\n"
        + "\n".join(f"- {r}" for r in reglas)
        + f"\nHoy es {DIAS[hoy.weekday()]} {hoy.isoformat()}."
    )


def _leer_fecha(texto: Any) -> date | None:
    try:
        return datetime.strptime(str(texto), "%Y-%m-%d").date()
    except ValueError:
        return None


def ejecutar_herramienta(
    nombre: str, args: dict[str, Any], agenda: AgendaPuerto, negocio: Negocio
) -> str:
    if nombre == "consultar_info_negocio":
        return negocio.info

    if nombre == "ver_disponibilidad":
        dia = _leer_fecha(args.get("fecha"))
        if dia is None:
            return "Fecha inválida. Usa el formato AAAA-MM-DD."
        if dia < date.today():
            return "Esa fecha ya pasó."
        libres = agenda.horas_libres(dia, negocio)
        return ", ".join(libres) if libres else "No hay horas disponibles ese día."

    if nombre == "agendar_cita":
        try:
            # El modelo a veces manda el teléfono como número: se normaliza todo a texto.
            cita = Cita(**{k: str(v).strip() for k, v in args.items()})
        except TypeError:
            return "Faltan datos para agendar. Pide nombre, teléfono, fecha, hora y motivo."
        if not all(vars(cita).values()):
            return "Faltan datos para agendar. Pide nombre, teléfono, fecha, hora y motivo."
        if any(len(getattr(cita, campo)) > tope for campo, tope in LIMITES_CITA.items()):
            return "Algún dato es demasiado largo. Pide al cliente que lo resuma."
        dia = _leer_fecha(cita.fecha)
        if dia is None or dia < date.today():
            return "Fecha inválida o pasada. Pide otra fecha."
        if cita.hora not in negocio.horas_del_dia(dia):
            return "Esa hora no existe en el horario del negocio. Consulta la disponibilidad."
        if not agenda.agendar(cita):
            return "Esa hora ya está ocupada. Ofrece otra."
        return "Cita agendada."

    return f"Herramienta desconocida: {nombre}"


def responder(
    historial: list[dict[str, Any]],
    agenda: AgendaPuerto,
    negocio: Negocio,
    proveedor: Proveedor | None = None,
) -> str:
    """Recibe el historial neutral, ejecuta herramientas si hace falta y devuelve el texto final.

    Agrega al historial los turnos intermedios para mantener la sesión.
    """
    proveedor = proveedor or obtener_proveedor()
    sistema = _prompt_sistema(negocio)

    for _ in range(settings.max_pasos_agente):
        resp = proveedor.generar(sistema, historial, HERRAMIENTAS)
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
                    Resultado(
                        c.id, c.nombre, ejecutar_herramienta(c.nombre, c.args, agenda, negocio)
                    )
                    for c in resp.llamadas
                ],
            }
        )

    return "Disculpa, no pude completar la solicitud. Te derivo con el personal."
