import copy
from datetime import date, timedelta

import pytest
from pydantic import ValidationError
from sqlalchemy import select

from app.edicion import NegocioEdicion, diferencias, vista
from app.modelos import AuditoriaDB
from app.negocio import Cita, Servicio, desde_json

CLAVE = "clave-de-prueba-123"
NEGOCIO = "consultorio-demo"


def _lunes() -> str:
    d = date.today() + timedelta(days=1)
    while d.weekday() != 0:
        d += timedelta(days=1)
    return d.isoformat()


def _entrar(cliente, cuentas, rol="admin", email="dueno@consultorio.test", negocio=NEGOCIO):
    cuentas.crear_usuario(email, "Dueña", rol, CLAVE, negocio)
    assert cliente.post("/auth/login", json={"email": email, "clave": CLAVE}).status_code == 200


def _formulario(cliente) -> dict:
    """El negocio tal como lo devuelve el panel, listo para volver a enviarse."""
    datos = cliente.get("/panel/negocio").json()
    datos.pop("slug"), datos.pop("rubro")
    return datos


# ---------- Validación ----------


def _base() -> dict:
    return {
        "nombre": "Consultorio",
        "saludo": "Hola",
        "sugerencias": ["¿Horarios?"],
        "info": "Quito",
        "reglas_extra": "",
        "duracion_min": 30,
        "servicios": [{"nombre": "Limpieza", "precio": "$30"}],
        "horario": {"0": [["09:00", "13:00"]]},
    }


def test_un_formulario_correcto_se_acepta_y_se_normaliza():
    datos = _base() | {
        "nombre": "  Consultorio  ",
        "horario": {
            "2": [["15:00", "18:00"], ["09:00", "13:00"]],
            "0": [["09:00", "17:00"]],
            "6": [],
        },
    }
    ok = NegocioEdicion(**datos)
    assert ok.nombre == "Consultorio"
    assert list(ok.horario) == ["0", "2"]  # el domingo sin tramos es un día cerrado
    assert ok.horario["2"] == [["09:00", "13:00"], ["15:00", "18:00"]]  # tramos ordenados


@pytest.mark.parametrize(
    "cambio",
    [
        {"nombre": ""},
        {"nombre": "x" * 121},
        {"saludo": "x" * 401},
        {"info": "x" * 2001},
        {"reglas_extra": "x" * 601},
        {"sugerencias": ["a"] * 6},
        {"sugerencias": ["x" * 81]},
        {"duracion_min": 5},
        {"duracion_min": 241},
        {"servicios": [{"nombre": "A", "precio": "$1"}] * 2},  # nombre repetido
        {"servicios": [{"nombre": "A", "precio": ""}]},
        {"servicios": [{"nombre": "A", "precio": "x" * 61}]},
        {"servicios": [{"nombre": f"s{i}", "precio": "$1"} for i in range(41)]},
        {"horario": {}},  # no abre ningún día
        {"horario": {"0": []}},
        {"horario": {"7": [["09:00", "13:00"]]}},
        {"horario": {"lunes": [["09:00", "13:00"]]}},
        {"horario": {"0": [["13:00", "09:00"]]}},  # cierra antes de abrir
        {"horario": {"0": [["09:00", "09:00"]]}},
        {"horario": {"0": [["9:00", "13:00"]]}},  # formato
        {"horario": {"0": [["09:00", "25:00"]]}},
        {"horario": {"0": [["09:00", "13:00"], ["12:00", "15:00"]]}},  # se superponen
        {"horario": {"0": [["09:00", "10:00"]] * 4}},
        {"horario": {"0": [["09:00", "09:20"]]}},  # no cabe una cita de 30 min
        {"slug": "otro-negocio"},  # no se puede cambiar el slug...
        {"rubro": "Casino"},  # ...ni el rubro
        {"descripcion_asistente": "un casino"},  # ...ni cómo se presenta el asistente
    ],
)
def test_lo_que_no_cumple_los_limites_se_rechaza(cambio):
    with pytest.raises(ValidationError):
        NegocioEdicion(**(_base() | cambio))


def test_el_precio_es_texto_libre():
    ok = NegocioEdicion(
        **_base() | {"servicios": [{"nombre": "Esterilización", "precio": "Consultar"}]}
    )
    assert ok.servicios[0].precio == "Consultar"


# ---------- Lo que lee el asistente ----------


def test_la_ficha_del_asistente_sale_de_los_datos_estructurados(repo):
    ficha = repo.obtener_negocio(NEGOCIO).ficha()
    assert "- Limpieza dental: $30" in ficha
    assert "- Sábado: 09:00 a 12:00" in ficha and "- Domingo: cerrado" in ficha
    assert "Duración de cada cita: 30 minutos." in ficha
    assert "Ambato" in ficha  # el texto libre se conserva


def test_la_ficha_muestra_descripcion_y_varios_tramos():
    negocio = desde_json(
        {
            "slug": "x",
            "nombre": "X",
            "rubro": "r",
            "descripcion_asistente": "d",
            "saludo": "s",
            "sugerencias": [],
            "info": "Hola",
            "duracion_min": 30,
            "horario": {"0": [["09:00", "13:00"], ["15:00", "18:00"]]},
            "servicios": [{"nombre": "Corte", "precio": "desde $5", "descripcion": "con lavado"}],
        }
    )
    ficha = negocio.ficha()
    assert "- Corte: desde $5 (con lavado)" in ficha
    assert "- Lunes: 09:00 a 13:00 y 15:00 a 18:00" in ficha
    assert negocio.servicios == (Servicio("Corte", "desde $5", "con lavado"),)


def test_un_negocio_sin_servicios_sigue_funcionando():
    negocio = desde_json(
        {
            "slug": "x",
            "nombre": "X",
            "rubro": "r",
            "descripcion_asistente": "d",
            "saludo": "s",
            "sugerencias": [],
            "info": "Hola",
            "duracion_min": 30,
            "horario": {"0": [["09:00", "10:00"]]},
        }
    )
    assert "Servicios" not in negocio.ficha()


def test_diferencias_detalla_precios_y_servicios_quitados(repo):
    antes = repo.obtener_negocio(NEGOCIO)
    nuevo = copy.deepcopy(vista(antes))
    nuevo["servicios"][1]["precio"] = "$35"  # limpieza dental: $30 -> $35
    nuevo["servicios"].pop()  # se quita ortodoncia
    nuevo.pop("slug"), nuevo.pop("rubro")
    d = diferencias(antes, nuevo)
    assert d["campos"] == ["servicios"]
    assert d["precios"] == [{"servicio": "Limpieza dental", "antes": "$30", "despues": "$35"}]
    assert d["servicios_quitados"] == ["Ortodoncia (control mensual)"]


# ---------- API ----------


def test_el_panel_del_dueno_exige_sesion(cliente):
    assert cliente.get("/panel/negocio").status_code == 401
    assert cliente.put("/panel/negocio", json=_base()).status_code == 401
    assert cliente.get("/panel/resumen").status_code == 401


def test_el_personal_no_edita_ni_ve_metricas(cliente, cuentas):
    _entrar(cliente, cuentas, rol="personal")
    assert cliente.get("/panel/negocio").status_code == 403
    assert cliente.put("/panel/negocio", json=_base()).status_code == 403
    assert cliente.get("/panel/resumen").status_code == 403


def test_el_superadmin_no_edita_desde_el_panel_de_un_negocio(cliente, cuentas):
    cuentas.crear_usuario("root@p.test", "Root", "superadmin", CLAVE)
    cliente.post("/auth/login", json={"email": "root@p.test", "clave": CLAVE})
    assert cliente.get("/panel/negocio").status_code == 403


def test_el_admin_ve_su_negocio_con_slug_y_rubro(cliente, cuentas):
    _entrar(cliente, cuentas)
    datos = cliente.get("/panel/negocio").json()
    assert datos["slug"] == NEGOCIO and datos["rubro"] == "Consultorio odontológico"
    assert datos["servicios"][0] == {
        "nombre": "Consulta y revisión",
        "precio": "$15",
        "descripcion": "",
    }
    assert datos["horario"]["5"] == [["09:00", "12:00"]] and "6" not in datos["horario"]


def test_los_cambios_llegan_al_asistente_y_a_la_pagina_publica(cliente, cuentas, repo):
    _entrar(cliente, cuentas)
    f = _formulario(cliente)
    f["nombre"] = "Sonrisa Plus"
    f["saludo"] = "Hola, bienvenido a Sonrisa Plus"
    f["servicios"][1]["precio"] = "$35"
    f["horario"]["6"] = [["09:00", "11:00"]]  # ahora abre los domingos
    r = cliente.put("/panel/negocio", json=f)
    assert r.status_code == 200 and r.json()["negocio"]["nombre"] == "Sonrisa Plus"

    negocio = repo.obtener_negocio(NEGOCIO)
    assert (
        "- Limpieza dental: $35" in negocio.ficha()
        and "- Domingo: 09:00 a 11:00" in negocio.ficha()
    )
    publico = cliente.get(f"/negocios/{NEGOCIO}").json()
    assert publico["nombre"] == "Sonrisa Plus" and publico["saludo"].endswith("Sonrisa Plus")
    # el domingo ya tiene horas para agendar
    domingo = date.today() + timedelta(days=(6 - date.today().weekday()) % 7 or 7)
    assert repo.agenda(NEGOCIO).horas_libres(domingo, negocio) == [
        "09:00",
        "09:30",
        "10:00",
        "10:30",
    ]


def test_cambiar_un_precio_deja_rastro_con_el_valor_anterior(cliente, cuentas, repo):
    _entrar(cliente, cuentas)
    f = _formulario(cliente)
    f["servicios"][1]["precio"] = "$35"
    cliente.put("/panel/negocio", json=f)
    with repo._fabrica() as sesion:
        fila = sesion.scalars(
            select(AuditoriaDB).where(AuditoriaDB.accion == "negocio.editar")
        ).one()
    assert fila.objeto == f"negocio:{NEGOCIO}"
    assert fila.detalle["campos"] == ["servicios"]
    assert fila.detalle["precios"] == [
        {"servicio": "Limpieza dental", "antes": "$30", "despues": "$35"}
    ]


def test_guardar_sin_cambios_no_ensucia_la_auditoria(cliente, cuentas, repo):
    _entrar(cliente, cuentas)
    assert cliente.put("/panel/negocio", json=_formulario(cliente)).status_code == 200
    with repo._fabrica() as sesion:
        assert (
            sesion.scalars(select(AuditoriaDB).where(AuditoriaDB.accion == "negocio.editar")).all()
            == []
        )


def test_un_formulario_invalido_da_422_y_no_cambia_nada(cliente, cuentas, repo):
    _entrar(cliente, cuentas)
    f = _formulario(cliente)
    f["duracion_min"] = 3
    assert cliente.put("/panel/negocio", json=f).status_code == 422
    f = _formulario(cliente)
    f["slug"] = "otro"  # intentar cambiar el slug
    assert cliente.put("/panel/negocio", json=f).status_code == 422
    assert repo.obtener_negocio(NEGOCIO).duracion_min == 30


def test_no_se_edita_el_negocio_de_otro(cliente, cuentas, repo):
    _entrar(cliente, cuentas)  # admin del consultorio
    antes = repo.obtener_negocio("barberia-demo")
    f = _formulario(cliente)
    f["nombre"] = "Hackeado"
    cliente.put("/panel/negocio", json=f)  # no hay forma de apuntar a otro slug
    assert repo.obtener_negocio("barberia-demo") == antes
    assert repo.obtener_negocio(NEGOCIO).nombre == "Hackeado"


def test_avisa_de_las_citas_que_quedan_fuera_del_nuevo_horario(cliente, cuentas, repo):
    repo.agenda(NEGOCIO).agendar(Cita("Ana", "0991112233", _lunes(), "10:00", "limpieza"))
    repo.agenda(NEGOCIO).agendar(Cita("Beto", "0991112244", _lunes(), "16:00", "revisión"))
    _entrar(cliente, cuentas)
    f = _formulario(cliente)
    f["horario"]["0"] = [["09:00", "12:00"]]  # los lunes ya no se atiende por la tarde
    r = cliente.put("/panel/negocio", json=f).json()
    assert r["citas_fuera_de_horario"] == 1
    assert len(repo.agenda(NEGOCIO).listar()) == 2  # las citas no se borran


def test_un_negocio_con_datos_antiguos_se_puede_abrir_para_corregirlo(cliente, cuentas, repo):
    repo.actualizar_negocio(NEGOCIO, {"info": "x" * 3000, "horario": {"0": [["09:00", "09:10"]]}})
    _entrar(cliente, cuentas)
    r = cliente.get("/panel/negocio")
    assert r.status_code == 200 and len(r.json()["info"]) == 3000


def test_el_repositorio_solo_acepta_campos_editables(repo):
    with pytest.raises(ValueError):
        repo.actualizar_negocio(NEGOCIO, {"rubro": "Casino"})
    with pytest.raises(ValueError):
        repo.actualizar_negocio(NEGOCIO, {"slug": "otro"})
    assert repo.actualizar_negocio("no-existe", {"nombre": "x"}) is False


def test_un_put_de_otro_origen_se_rechaza(cliente, cuentas):
    _entrar(cliente, cuentas)
    r = cliente.put(
        "/panel/negocio", json=_formulario(cliente), headers={"Origin": "https://malo.example"}
    )
    assert r.status_code == 403


# ---------- Métricas ----------


def test_el_resumen_cuenta_citas_y_conversaciones_del_negocio(cliente, cuentas, repo):
    hoy = date.today()
    agenda = repo.agenda(NEGOCIO)
    agenda.agendar(Cita("Ana", "1", _lunes(), "10:00", "a"))
    agenda.agendar(Cita("Beto", "2", _lunes(), "10:30", "b"))
    agenda.cambiar_estado(agenda.listar()[1].id, "cancelada")
    repo.agenda("barberia-demo").agendar(Cita("Ajeno", "3", _lunes(), "10:00", "c"))
    repo.guardar_turnos(NEGOCIO, "c1", [{"rol": "usuario", "texto": "hola"}], 0)
    repo.guardar_turnos(
        NEGOCIO, "c2", [{"rol": "usuario", "texto": "ayuda"}], 0, derivar_motivo="x"
    )
    repo.guardar_turnos(
        "barberia-demo", "c3", [{"rol": "usuario", "texto": "hola"}], 0, derivar_motivo="x"
    )
    _entrar(cliente, cuentas)

    r = cliente.get("/panel/resumen").json()
    assert r["conversaciones"] == {
        "este_mes": 2,
        "derivadas_este_mes": 1,
        "resueltas_solo_por_el_asistente": 1,
        "en_espera": 1,
    }
    citas = r["citas"]
    assert citas["por_confirmar"] == 1 and len(citas["por_dia"]) == 7
    assert citas["por_dia"][0]["fecha"] == hoy.isoformat()
    en_7_dias = date.fromisoformat(_lunes()) <= hoy + timedelta(days=6)
    assert citas["proximos_7_dias"] == (1 if en_7_dias else 0)


def test_el_resumen_de_un_negocio_vacio_es_cero(cliente, cuentas):
    _entrar(cliente, cuentas, email="d@b.test", negocio="barberia-demo")
    r = cliente.get("/panel/resumen").json()
    assert r["citas"]["por_confirmar"] == 0 and r["conversaciones"]["este_mes"] == 0
