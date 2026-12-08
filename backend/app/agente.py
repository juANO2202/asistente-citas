"""Agente de atención: bucle de tool calling con la API de Anthropic."""

from datetime import date, datetime
from typing import Any

from anthropic import Anthropic

from app.config import settings
from app.negocio import INFO_DEMO, Agenda, Cita

HERRAMIENTAS: list[dict[str, Any]] = [
    {
        "name": "consultar_info_negocio",
        "description": "Devuelve horarios, dirección, servicios, precios y formas de pago del negocio.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "ver_disponibilidad",
        "description": "Lista las horas libres para una fecha.",
        "input_schema": {
            "type": "object",
            "properties": {"fecha": {"type": "string", "description": "AAAA-MM-DD"}},
            "required": ["fecha"],
        },
    },
    {
        "name": "agendar_cita",
        "description": "Agenda una cita. Usar solo cuando el cliente confirmó fecha, hora y datos.",
        "input_schema": {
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
        f"Hoy es {hoy.isoformat()} ({hoy.strftime('%A')})."
    )


def ejecutar_herramienta(nombre: str, args: dict[str, Any], agenda: Agenda) -> str:
    if nombre == "consultar_info_negocio":
        return INFO_DEMO
    if nombre == "ver_disponibilidad":
        try:
            dia = datetime.strptime(args["fecha"], "%Y-%m-%d").date()
        except ValueError:
            return "Fecha inválida. Usa el formato AAAA-MM-DD."
        if dia < date.today():
            return "Esa fecha ya pasó."
        libres = agenda.horas_libres(args["fecha"], dia.weekday())
        return ", ".join(libres) if libres else "No hay horas disponibles ese día."
    if nombre == "agendar_cita":
        ok = agenda.agendar(Cita(**args))
        return "Cita agendada." if ok else "Esa hora ya está ocupada. Ofrece otra."
    return f"Herramienta desconocida: {nombre}"


def responder(mensajes: list[dict[str, Any]], agenda: Agenda, cliente: Anthropic | None = None) -> str:
    """Recibe el historial (formato Anthropic) y devuelve la respuesta final en texto.

    Modifica `mensajes` agregando los turnos intermedios (útil para mantener la sesión).
    """
    cliente = cliente or Anthropic(api_key=settings.anthropic_api_key)

    for _ in range(settings.max_pasos_agente):
        resp = cliente.messages.create(
            model=settings.modelo_agente,
            max_tokens=settings.max_tokens,
            system=_prompt_sistema(),
            tools=HERRAMIENTAS,
            messages=mensajes,
        )
        mensajes.append({"role": "assistant", "content": resp.content})

        if resp.stop_reason != "tool_use":
            return "".join(b.text for b in resp.content if b.type == "text")

        resultados = [
            {
                "type": "tool_result",
                "tool_use_id": b.id,
                "content": ejecutar_herramienta(b.name, b.input, agenda),
            }
            for b in resp.content
            if b.type == "tool_use"
        ]
        mensajes.append({"role": "user", "content": resultados})

    return "Disculpa, no pude completar la solicitud. Te derivo con el personal."
