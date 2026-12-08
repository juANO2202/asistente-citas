from datetime import date, timedelta
from types import SimpleNamespace

from app.agente import ejecutar_herramienta, responder
from app.negocio import Agenda


def _proximo_lunes() -> date:
    d = date.today() + timedelta(days=1)
    while d.weekday() != 0:
        d += timedelta(days=1)
    return d


def test_disponibilidad_y_agendado():
    agenda = Agenda()
    f = _proximo_lunes().isoformat()
    assert "09:00" in ejecutar_herramienta("ver_disponibilidad", {"fecha": f}, agenda)
    args = {
        "nombre": "Ana",
        "telefono": "0999999999",
        "fecha": f,
        "hora": "09:00",
        "motivo": "limpieza",
    }
    assert ejecutar_herramienta("agendar_cita", args, agenda) == "Cita agendada."
    assert "ocupada" in ejecutar_herramienta("agendar_cita", args, agenda)
    assert "09:00" not in ejecutar_herramienta("ver_disponibilidad", {"fecha": f}, agenda)


def test_domingo_cerrado():
    agenda = Agenda()
    d = date.today() + timedelta(days=1)
    while d.weekday() != 6:
        d += timedelta(days=1)
    assert "No hay horas" in ejecutar_herramienta("ver_disponibilidad", {"fecha": d.isoformat()}, agenda)


def test_bucle_del_agente_con_cliente_falso():
    """El agente llama una herramienta y luego responde con texto."""
    llamada_herramienta = SimpleNamespace(
        stop_reason="tool_use",
        content=[SimpleNamespace(type="tool_use", id="t1", name="consultar_info_negocio", input={})],
    )
    final = SimpleNamespace(
        stop_reason="end_turn",
        content=[SimpleNamespace(type="text", text="La limpieza cuesta $30.")],
    )
    respuestas = iter([llamada_herramienta, final])
    falso = SimpleNamespace(messages=SimpleNamespace(create=lambda **_: next(respuestas)))

    mensajes = [{"role": "user", "content": "¿Cuánto cuesta una limpieza?"}]
    assert responder(mensajes, Agenda(), cliente=falso) == "La limpieza cuesta $30."
    assert mensajes[2]["content"][0]["type"] == "tool_result"
