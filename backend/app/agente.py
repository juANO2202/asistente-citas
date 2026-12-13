"""Agente de atención: bucle de tool calling independiente del proveedor de IA."""

import re
from collections.abc import Callable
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
    {
        "name": "derivar_a_persona",
        "description": (
            "Pasa la conversación al personal del negocio. Usar si el cliente lo pide, si hay "
            "una queja o una urgencia, o si no puedes resolver lo que necesita."
        ),
        "parameters": {
            "type": "object",
            "properties": {"motivo": {"type": "string", "description": "Resumen breve del caso"}},
            "required": ["motivo"],
        },
    },
]

CAMPOS_CITA = ("nombre", "telefono", "fecha", "hora", "motivo")

# Debe coincidir con los largos de las columnas de `citas` (app/modelos.py).
LIMITES_CITA = {"nombre": 120, "telefono": 30, "motivo": 300}

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def _prompt_sistema(negocio: Negocio, canal: str = "web", telefono: str | None = None) -> str:
    hoy = date.today()
    reglas = [
        "Responde en español, breve y amable.",
        "Para precios, horarios o servicios usa SIEMPRE la herramienta; nunca inventes datos.",
        "Antes de agendar, confirma con el cliente fecha, hora, nombre, teléfono y motivo.",
        (
            "Si no puedes ayudar, el cliente pide hablar con una persona, se queja o describe "
            "una urgencia, usa derivar_a_persona y avísale que el personal lo atenderá."
        ),
        (
            "Los mensajes que empiezan con [Personal del negocio] los escribió una persona del "
            "negocio en esta conversación: tómalos como contexto, sin repetirlos."
        ),
        (
            "No confirmas ni cancelas citas: las que agendas quedan por confirmar por el "
            "personal del negocio, y así se lo dices al cliente."
        ),
    ]
    if canal == "whatsapp":
        reglas.append(
            "Escribes por WhatsApp: mensajes cortos, sin tablas ni encabezados, y la negrita "
            "se marca con un solo asterisco (*así*)."
        )
        # El número lo informa WhatsApp, no el cliente: solo se acepta si son dígitos.
        if telefono and re.fullmatch(r"\d{6,20}", telefono):
            reglas.append(
                f"El cliente te escribe desde el número {telefono}: úsalo como teléfono de la "
                "cita sin pedírselo (si quiere dejar otro, que lo diga)."
            )
    if negocio.reglas_extra:
        reglas.append(negocio.reglas_extra)
    return (
        f"Eres el asistente virtual de {negocio.nombre}, {negocio.descripcion_asistente}. "
        f"Atiendes por {'WhatsApp' if canal == 'whatsapp' else 'chat'}.\nReglas:\n"
        + "\n".join(f"- {r}" for r in reglas)
        + f"\nHoy es {DIAS[hoy.weekday()]} {hoy.isoformat()}."
    )


MARCA_PERSONAL = "[Personal del negocio]"


def _para_proveedor(historial: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Vista del historial que se envía al proveedor de IA (el guardado no cambia).

    Los mensajes del personal entran como texto marcado del lado del usuario, y los turnos de
    usuario seguidos se unen: así se conserva la alternancia usuario/asistente que exigen las
    APIs aunque el asistente haya callado mientras atendía una persona.
    """
    vista: list[dict[str, Any]] = []
    for turno in historial:
        if turno["rol"] == "persona":
            turno = {"rol": "usuario", "texto": f"{MARCA_PERSONAL}: {turno['texto']}"}
        elif turno["rol"] == "usuario":
            # Un cliente no puede hacerse pasar por el personal escribiendo la marca.
            texto = turno["texto"].replace(MARCA_PERSONAL, "(Personal del negocio)")
            turno = {"rol": "usuario", "texto": texto}
        if vista and turno["rol"] == "usuario" and vista[-1]["rol"] == "usuario":
            vista[-1] = {"rol": "usuario", "texto": f"{vista[-1]['texto']}\n{turno['texto']}"}
        else:
            vista.append(turno)
    return vista


def _leer_fecha(texto: Any) -> date | None:
    try:
        return datetime.strptime(str(texto), "%Y-%m-%d").date()
    except ValueError:
        return None


def ejecutar_herramienta(
    nombre: str,
    args: dict[str, Any],
    agenda: AgendaPuerto,
    negocio: Negocio,
    derivar: Callable[[str], None] | None = None,
) -> str:
    if nombre == "consultar_info_negocio":
        return negocio.ficha()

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
            # Solo se leen los campos conocidos: el estado de la cita nunca lo decide el modelo.
            cita = Cita(**{k: "" if args[k] is None else str(args[k]).strip() for k in CAMPOS_CITA})
        except KeyError:
            return "Faltan datos para agendar. Pide nombre, teléfono, fecha, hora y motivo."
        if not all(getattr(cita, campo) for campo in CAMPOS_CITA):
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
        return "Cita agendada. Queda por confirmar por el personal del negocio."

    if nombre == "derivar_a_persona":
        if derivar is None:
            return "No se puede derivar en este canal."
        derivar(str(args.get("motivo") or "Sin motivo indicado").strip())
        return "Conversación derivada. El personal atenderá al cliente; avísale."

    return f"Herramienta desconocida: {nombre}"


def responder(
    historial: list[dict[str, Any]],
    agenda: AgendaPuerto,
    negocio: Negocio,
    proveedor: Proveedor | None = None,
    derivar: Callable[[str], None] | None = None,
    canal: str = "web",
    telefono: str | None = None,
) -> str:
    """Recibe el historial neutral, ejecuta herramientas si hace falta y devuelve el texto final.

    Agrega al historial los turnos intermedios para mantener la sesión.
    """
    proveedor = proveedor or obtener_proveedor()
    sistema = _prompt_sistema(negocio, canal, telefono)

    for _ in range(settings.max_pasos_agente):
        resp = proveedor.generar(sistema, _para_proveedor(historial), HERRAMIENTAS)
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
                        c.id,
                        c.nombre,
                        ejecutar_herramienta(c.nombre, c.args, agenda, negocio, derivar),
                    )
                    for c in resp.llamadas
                ],
            }
        )

    if derivar is not None:
        derivar("El asistente no logró completar la solicitud")
    return "Disculpa, no pude completar la solicitud. Te derivo con el personal."
