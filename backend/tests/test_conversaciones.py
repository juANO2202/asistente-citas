import pytest
from google.genai import types
from sqlalchemy import select

from app.modelos import ConversacionDB, MensajeDB
from app.proveedores import crudo_a_json, crudo_desde_json
from app.proveedores.base import Llamada, Resultado
from app.repositorio import ConflictoConversacion


def _turnos():
    return [
        {"rol": "usuario", "texto": "¿Hay hora el lunes?"},
        {
            "rol": "asistente",
            "texto": "",
            "llamadas": [Llamada("t1", "ver_disponibilidad", {"fecha": "2026-12-14"})],
            "crudo": None,
        },
        {
            "rol": "herramienta",
            "resultados": [Resultado("t1", "ver_disponibilidad", "09:00, 10:00")],
        },
        {"rol": "asistente", "texto": "Sí: 09:00 o 10:00.", "llamadas": [], "crudo": None},
    ]


def test_el_historial_se_guarda_y_se_lee_igual(repo):
    repo.guardar_turnos("consultorio-demo", "c1", _turnos(), 0)
    leido = repo.cargar_historial("consultorio-demo", "c1")

    assert [t["rol"] for t in leido] == ["usuario", "asistente", "herramienta", "asistente"]
    assert leido[1]["llamadas"][0] == Llamada("t1", "ver_disponibilidad", {"fecha": "2026-12-14"})
    assert leido[2]["resultados"][0] == Resultado("t1", "ver_disponibilidad", "09:00, 10:00")
    assert leido[3]["texto"] == "Sí: 09:00 o 10:00."


def test_los_turnos_nuevos_se_agregan_al_final(repo):
    repo.guardar_turnos("consultorio-demo", "c1", _turnos()[:2], 0)
    repo.guardar_turnos("consultorio-demo", "c1", _turnos()[2:], 2)
    assert len(repo.cargar_historial("consultorio-demo", "c1")) == 4


def test_una_conversacion_inexistente_o_de_otro_negocio_da_none(repo):
    repo.guardar_turnos("consultorio-demo", "c1", _turnos(), 0)
    assert repo.cargar_historial("consultorio-demo", "otra") is None
    assert repo.cargar_historial("barberia-demo", "c1") is None


def test_dos_escrituras_sobre_la_misma_lectura_no_se_mezclan(repo):
    repo.guardar_turnos("consultorio-demo", "c1", _turnos()[:2], 0)
    repo.guardar_turnos("consultorio-demo", "c1", _turnos()[2:], 2)
    with pytest.raises(ConflictoConversacion):  # la segunda petición leyó con 2 turnos
        repo.guardar_turnos("consultorio-demo", "c1", _turnos()[2:], 2)
    assert len(repo.cargar_historial("consultorio-demo", "c1")) == 4


def test_no_se_puede_escribir_en_la_conversacion_de_otro_negocio(repo):
    repo.guardar_turnos("consultorio-demo", "c1", _turnos(), 0)
    with pytest.raises(ConflictoConversacion):
        repo.guardar_turnos("barberia-demo", "c1", _turnos(), 0)


def test_derivar_marca_la_conversacion_y_guarda_el_motivo(repo):
    repo.guardar_turnos("consultorio-demo", "c1", _turnos()[:2], 0, derivar_motivo="dolor fuerte")
    historial, derivada = repo.cargar_conversacion("consultorio-demo", "c1")

    assert derivada is True and len(historial) == 2
    repo.guardar_turnos("consultorio-demo", "c1", _turnos()[2:], 2, derivar_motivo="otro motivo")
    with repo._fabrica() as sesion:
        conv = sesion.get(ConversacionDB, "c1")
        assert conv.motivo_derivacion == "dolor fuerte"  # la primera derivación manda
        assert conv.derivada_en is not None


def test_una_conversacion_normal_no_esta_derivada(repo):
    repo.guardar_turnos("consultorio-demo", "c1", _turnos(), 0)
    assert repo.cargar_conversacion("consultorio-demo", "c1")[1] is False
    assert repo.cargar_conversacion("barberia-demo", "c1") is None


def test_las_firmas_de_gemini_sobreviven_al_guardado(repo, monkeypatch):
    monkeypatch.setattr("app.proveedores.settings.proveedor_ia", "gemini")
    crudo = types.Content(
        role="model",
        parts=[
            types.Part(text="ok", thought_signature=b"\x00\xfffirma"),
            types.Part.from_function_call(name="ver_disponibilidad", args={"fecha": "2026-12-14"}),
        ],
    )
    turno = {"rol": "asistente", "texto": "ok", "llamadas": [], "crudo": crudo}
    repo.guardar_turnos("consultorio-demo", "c1", [turno], 0)

    assert repo.cargar_historial("consultorio-demo", "c1")[0]["crudo"] == crudo


def test_el_crudo_de_otro_proveedor_no_se_reutiliza(monkeypatch):
    crudo = types.Content(role="model", parts=[types.Part(text="hola")])
    guardado = crudo_a_json(crudo)
    monkeypatch.setattr("app.proveedores.settings.proveedor_ia", "claude")
    assert crudo_desde_json(guardado) is None
    assert crudo_a_json(None) is None


def test_lo_que_no_aplica_a_un_turno_queda_como_null_de_sql(repo):
    repo.guardar_turnos("consultorio-demo", "c1", _turnos(), 0)
    with repo._fabrica() as sesion:
        filas = sesion.scalars(
            select(MensajeDB).where(MensajeDB.llamadas.is_(None), MensajeDB.crudo.is_(None))
        ).all()
    # El mensaje del usuario y la respuesta de la herramienta no tienen llamadas ni crudo.
    assert {f.rol for f in filas} >= {"usuario", "herramienta"}
