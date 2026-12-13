from datetime import date, timedelta

import pytest

from app import agente, main
from app.proveedores.base import Llamada, Respuesta


def _lunes() -> date:
    d = date.today() + timedelta(days=1)
    while d.weekday() != 0:
        d += timedelta(days=1)
    return d


class ProveedorFalso:
    """Primero pide agendar una cita; luego confirma. Sin llamar a ninguna API."""

    nombre = "falso"

    def __init__(self, args: dict):
        self._respuestas = iter(
            [
                Respuesta(texto="", llamadas=[Llamada("t1", "agendar_cita", args)]),
                Respuesta(texto="Listo, quedó agendada."),
            ]
        )

    def generar(self, sistema, historial, herramientas):
        return next(self._respuestas)


@pytest.fixture(autouse=True)
def sin_sesiones_previas():
    main.SESIONES.clear()


def _agendar_por_chat(cliente, monkeypatch, slug: str, **extra):
    args = {
        "nombre": "Ana",
        "telefono": 999999999,  # algunos modelos mandan el teléfono como número
        "fecha": _lunes().isoformat(),
        "hora": "10:00",
        "motivo": "limpieza",
    } | extra
    monkeypatch.setattr(agente, "obtener_proveedor", lambda: ProveedorFalso(args))
    return cliente.post(f"/negocios/{slug}/chat", json={"mensaje": "Quiero una cita"})


def test_lista_los_negocios_sin_exponer_su_informacion_interna(cliente):
    r = cliente.get("/negocios")
    assert r.status_code == 200
    datos = r.json()
    assert {n["slug"] for n in datos} >= {"consultorio-demo", "barberia-demo"}
    assert all("info" not in n and "horario" not in n for n in datos)


def test_negocio_inexistente_da_404(cliente):
    assert cliente.get("/negocios/no-existe").status_code == 404
    assert cliente.get("/negocios/no-existe/citas").status_code == 404
    assert cliente.post("/negocios/no-existe/chat", json={"mensaje": "hola"}).status_code == 404


def test_el_mensaje_se_valida(cliente):
    assert cliente.post("/negocios/barberia-demo/chat", json={"mensaje": ""}).status_code == 422
    largo = {"mensaje": "x" * 1001}
    assert cliente.post("/negocios/barberia-demo/chat", json=largo).status_code == 422


def test_una_cita_agendada_por_chat_queda_guardada(cliente, repo, monkeypatch):
    r = _agendar_por_chat(cliente, monkeypatch, "consultorio-demo")
    assert r.status_code == 200 and "agendada" in r.json()["respuesta"]

    [cita] = repo.agenda("consultorio-demo").listar()
    assert (cita.nombre, cita.telefono, cita.hora) == ("Ana", "999999999", "10:00")
    assert cliente.get("/negocios/consultorio-demo/citas").json()[0]["nombre"] == "Ana"


def test_la_agenda_publica_no_expone_telefonos(cliente, monkeypatch):
    _agendar_por_chat(cliente, monkeypatch, "consultorio-demo")
    [cita] = cliente.get("/negocios/consultorio-demo/citas").json()
    assert "telefono" not in cita and "999999999" not in str(cita)


def test_las_citas_de_un_negocio_no_aparecen_en_otro(cliente, monkeypatch):
    _agendar_por_chat(cliente, monkeypatch, "consultorio-demo")
    assert cliente.get("/negocios/barberia-demo/citas").json() == []


def test_datos_demasiado_largos_se_rechazan_sin_error_de_base(cliente, repo, monkeypatch):
    r = _agendar_por_chat(cliente, monkeypatch, "consultorio-demo", motivo="x" * 301)
    assert r.status_code == 200
    assert repo.agenda("consultorio-demo").listar() == []
