from datetime import date, timedelta

import pytest

from app.agente import _prompt_sistema, ejecutar_herramienta, responder
from app.negocio import Agenda, cargar_negocios
from app.proveedores.base import Llamada, Respuesta

NEGOCIOS = cargar_negocios()


def _proximo(dia_semana: int) -> date:
    d = date.today() + timedelta(days=1)
    while d.weekday() != dia_semana:
        d += timedelta(days=1)
    return d


def _args(fecha: date, hora: str = "10:00") -> dict:
    return {
        "nombre": "Ana",
        "telefono": "0999999999",
        "fecha": fecha.isoformat(),
        "hora": hora,
        "motivo": "limpieza",
    }


class ProveedorFalso:
    """Devuelve respuestas predefinidas; no gasta cuota de ninguna API."""

    nombre = "falso"

    def __init__(self, *respuestas: Respuesta):
        self._respuestas = iter(respuestas)
        self.llamadas_recibidas = 0

    def generar(self, sistema, historial, herramientas):
        self.llamadas_recibidas += 1
        return next(self._respuestas)


def test_se_cargan_los_negocios_de_ejemplo():
    assert {"consultorio-demo", "barberia-demo", "veterinaria-demo"} <= set(NEGOCIOS)


def test_los_horarios_respetan_duracion_y_cierre():
    consultorio = NEGOCIOS["consultorio-demo"]
    horas = consultorio.horas_del_dia(_proximo(0))
    assert horas[0] == "09:00" and horas[-1] == "16:30"
    barberia = NEGOCIOS["barberia-demo"]
    assert barberia.horas_del_dia(_proximo(0))[-1] == "18:00"  # turnos de 60 min
    assert consultorio.horas_del_dia(_proximo(6)) == []


def test_disponibilidad_y_agendado():
    negocio, agenda = NEGOCIOS["consultorio-demo"], Agenda()
    f = _proximo(0)
    assert "10:00" in ejecutar_herramienta(
        "ver_disponibilidad", {"fecha": f.isoformat()}, agenda, negocio
    )
    assert ejecutar_herramienta("agendar_cita", _args(f), agenda, negocio).startswith(
        "Cita agendada"
    )
    assert "ocupada" in ejecutar_herramienta("agendar_cita", _args(f), agenda, negocio)
    libres = ejecutar_herramienta("ver_disponibilidad", {"fecha": f.isoformat()}, agenda, negocio)
    assert "10:00" not in libres


def test_cada_negocio_tiene_su_propia_agenda():
    f = _proximo(0)
    agenda_a, agenda_b = Agenda(), Agenda()
    ejecutar_herramienta("agendar_cita", _args(f), agenda_a, NEGOCIOS["consultorio-demo"])
    assert agenda_b.citas == []


@pytest.mark.parametrize("hora", ["03:00", "10:15", "25:99", "17:00"])
def test_no_agenda_horas_fuera_del_horario(hora):
    negocio, agenda = NEGOCIOS["consultorio-demo"], Agenda()
    resultado = ejecutar_herramienta("agendar_cita", _args(_proximo(0), hora), agenda, negocio)
    assert "no existe" in resultado
    assert agenda.citas == []


def test_no_agenda_en_domingo_ni_en_fechas_pasadas():
    negocio, agenda = NEGOCIOS["consultorio-demo"], Agenda()
    assert "no existe" in ejecutar_herramienta("agendar_cita", _args(_proximo(6)), agenda, negocio)
    ayer = date.today() - timedelta(days=1)
    assert "pasada" in ejecutar_herramienta("agendar_cita", _args(ayer), agenda, negocio)
    assert "No hay horas" in ejecutar_herramienta(
        "ver_disponibilidad", {"fecha": _proximo(6).isoformat()}, agenda, negocio
    )


def test_agendar_con_datos_incompletos_no_rompe():
    negocio = NEGOCIOS["consultorio-demo"]
    assert "Faltan datos" in ejecutar_herramienta(
        "agendar_cita", {"nombre": "Ana"}, Agenda(), negocio
    )


def test_el_prompt_incluye_el_nombre_y_las_reglas_del_negocio():
    prompt = _prompt_sistema(NEGOCIOS["veterinaria-demo"])
    assert "Veterinaria Patitas" in prompt and "mascota" in prompt


def test_bucle_del_agente_llama_herramienta_y_responde():
    negocio = NEGOCIOS["consultorio-demo"]
    proveedor = ProveedorFalso(
        Respuesta(texto="", llamadas=[Llamada("t1", "consultar_info_negocio", {})]),
        Respuesta(texto="La limpieza cuesta $30."),
    )
    historial = [{"rol": "usuario", "texto": "¿Cuánto cuesta una limpieza?"}]

    assert responder(historial, Agenda(), negocio, proveedor=proveedor) == "La limpieza cuesta $30."
    assert historial[2]["rol"] == "herramienta"
    assert "$30" in historial[2]["resultados"][0].contenido


def test_limite_de_pasos_evita_bucle_infinito():
    siempre_llama = [
        Respuesta(texto="", llamadas=[Llamada("t", "consultar_info_negocio", {})])
    ] * 20
    proveedor = ProveedorFalso(*siempre_llama)

    texto = responder(
        [{"rol": "usuario", "texto": "hola"}],
        Agenda(),
        NEGOCIOS["consultorio-demo"],
        proveedor=proveedor,
    )

    assert "derivo" in texto
    assert proveedor.llamadas_recibidas == 6


def test_derivar_avisa_al_sistema_con_el_motivo():
    motivos: list[str] = []
    resultado = ejecutar_herramienta(
        "derivar_a_persona",
        {"motivo": "dolor fuerte"},
        Agenda(),
        NEGOCIOS["consultorio-demo"],
        derivar=motivos.append,
    )
    assert motivos == ["dolor fuerte"] and "derivada" in resultado


def test_derivar_sin_canal_no_rompe():
    resultado = ejecutar_herramienta(
        "derivar_a_persona", {"motivo": "x"}, Agenda(), NEGOCIOS["consultorio-demo"]
    )
    assert "No se puede derivar" in resultado


def test_el_modelo_no_puede_decidir_el_estado_de_la_cita():
    agenda = Agenda()
    args = _args(_proximo(0)) | {"estado": "confirmada"}
    ejecutar_herramienta("agendar_cita", args, agenda, NEGOCIOS["consultorio-demo"])
    assert agenda.citas[0].estado == "por_confirmar"


def test_al_agotar_los_pasos_el_asistente_deriva():
    motivos: list[str] = []
    siempre_llama = [
        Respuesta(texto="", llamadas=[Llamada("t", "consultar_info_negocio", {})])
    ] * 20
    responder(
        [{"rol": "usuario", "texto": "hola"}],
        Agenda(),
        NEGOCIOS["consultorio-demo"],
        proveedor=ProveedorFalso(*siempre_llama),
        derivar=motivos.append,
    )
    assert len(motivos) == 1


def test_el_prompt_explica_que_las_citas_quedan_por_confirmar():
    prompt = _prompt_sistema(NEGOCIOS["consultorio-demo"])
    assert "derivar_a_persona" in prompt and "por confirmar" in prompt
