from datetime import date, timedelta

from app.agente import ejecutar_herramienta, responder
from app.negocio import Agenda
from app.proveedores.base import Llamada, Respuesta


def _proximo(dia_semana: int) -> date:
    d = date.today() + timedelta(days=1)
    while d.weekday() != dia_semana:
        d += timedelta(days=1)
    return d


class ProveedorFalso:
    """Devuelve respuestas predefinidas; no gasta cuota de ninguna API."""

    nombre = "falso"

    def __init__(self, *respuestas: Respuesta):
        self._respuestas = iter(respuestas)
        self.llamadas_recibidas = 0

    def generar(self, sistema, historial, herramientas):
        self.llamadas_recibidas += 1
        return next(self._respuestas)


def test_disponibilidad_y_agendado():
    agenda = Agenda()
    f = _proximo(0).isoformat()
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
    resultado = ejecutar_herramienta(
        "ver_disponibilidad", {"fecha": _proximo(6).isoformat()}, Agenda()
    )
    assert "No hay horas" in resultado


def test_agendar_con_datos_incompletos_no_rompe():
    assert "Faltan datos" in ejecutar_herramienta("agendar_cita", {"nombre": "Ana"}, Agenda())


def test_bucle_del_agente_llama_herramienta_y_responde():
    proveedor = ProveedorFalso(
        Respuesta(texto="", llamadas=[Llamada("t1", "consultar_info_negocio", {})]),
        Respuesta(texto="La limpieza cuesta $30."),
    )
    historial = [{"rol": "usuario", "texto": "¿Cuánto cuesta una limpieza?"}]

    assert responder(historial, Agenda(), proveedor=proveedor) == "La limpieza cuesta $30."
    assert historial[2]["rol"] == "herramienta"
    assert "$30" in historial[2]["resultados"][0].contenido


def test_limite_de_pasos_evita_bucle_infinito():
    siempre_llama = [
        Respuesta(texto="", llamadas=[Llamada("t", "consultar_info_negocio", {})])
    ] * 20
    proveedor = ProveedorFalso(*siempre_llama)

    texto = responder([{"rol": "usuario", "texto": "hola"}], Agenda(), proveedor=proveedor)

    assert "derivo" in texto
    assert proveedor.llamadas_recibidas == 6
