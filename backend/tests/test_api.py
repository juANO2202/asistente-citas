from datetime import date, timedelta

from app import agente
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


class ProveedorQueRecuerda:
    """Responde con cuántos turnos del historial recibió, para comprobar que lo recuerda."""

    nombre = "recuerda"

    def __init__(self):
        self.vistos: list[int] = []

    def generar(self, sistema, historial, herramientas):
        self.vistos.append(len(historial))
        return Respuesta(texto=f"turnos: {len(historial)}")


def _chat(cliente, slug, mensaje, sesion_id=None):
    r = cliente.post(f"/negocios/{slug}/chat", json={"mensaje": mensaje, "sesion_id": sesion_id})
    assert r.status_code == 200, r.text
    return r.json()


def test_la_conversacion_sobrevive_entre_peticiones(cliente, monkeypatch):
    proveedor = ProveedorQueRecuerda()
    monkeypatch.setattr(agente, "obtener_proveedor", lambda: proveedor)

    primera = _chat(cliente, "consultorio-demo", "hola")
    segunda = _chat(cliente, "consultorio-demo", "otra vez", primera["sesion_id"])

    assert segunda["sesion_id"] == primera["sesion_id"]
    assert proveedor.vistos == [1, 3]  # usuario / usuario + asistente + usuario


def test_un_sesion_id_desconocido_empieza_una_conversacion_nueva(cliente, monkeypatch):
    monkeypatch.setattr(agente, "obtener_proveedor", lambda: ProveedorQueRecuerda())
    r = _chat(cliente, "consultorio-demo", "hola", "id-inventado-por-el-cliente")
    assert r["sesion_id"] != "id-inventado-por-el-cliente"


def test_no_se_puede_continuar_la_conversacion_de_otro_negocio(cliente, monkeypatch):
    proveedor = ProveedorQueRecuerda()
    monkeypatch.setattr(agente, "obtener_proveedor", lambda: proveedor)

    ajena = _chat(cliente, "consultorio-demo", "hola")
    propia = _chat(cliente, "barberia-demo", "hola", ajena["sesion_id"])

    assert propia["sesion_id"] != ajena["sesion_id"]
    assert proveedor.vistos == [1, 1]  # la barbería no vio el historial del consultorio


def test_la_conversacion_con_herramientas_se_guarda_completa(cliente, repo, monkeypatch):
    r = _agendar_por_chat(cliente, monkeypatch, "consultorio-demo")
    historial = repo.cargar_historial("consultorio-demo", r.json()["sesion_id"])

    assert [t["rol"] for t in historial] == ["usuario", "asistente", "herramienta", "asistente"]
    assert historial[1]["llamadas"][0].nombre == "agendar_cita"
    assert historial[2]["resultados"][0].contenido.startswith("Cita agendada")


class ProveedorQueDeriva:
    """Pide derivar a una persona y luego avisa al cliente."""

    nombre = "deriva"

    def __init__(self):
        self.pasos = iter(
            [
                Respuesta(
                    texto="",
                    llamadas=[Llamada("d1", "derivar_a_persona", {"motivo": "dolor fuerte"})],
                ),
                Respuesta(texto="Te paso con el personal."),
            ]
        )
        self.llamadas = 0

    def generar(self, sistema, historial, herramientas):
        self.llamadas += 1
        return next(self.pasos)


def test_el_asistente_deriva_y_despues_calla(cliente, repo, monkeypatch):
    proveedor = ProveedorQueDeriva()
    monkeypatch.setattr(agente, "obtener_proveedor", lambda: proveedor)

    primera = _chat(cliente, "consultorio-demo", "Me duele mucho una muela")
    assert primera["derivada"] is True and primera["respuesta"] == "Te paso con el personal."
    historial, derivada = repo.cargar_conversacion("consultorio-demo", primera["sesion_id"])
    assert derivada is True

    segunda = _chat(cliente, "consultorio-demo", "¿hola? ¿alguien?", primera["sesion_id"])
    assert segunda["derivada"] is True and "personal" in segunda["respuesta"]
    assert proveedor.llamadas == 2  # no se volvió a llamar a la IA
    historial, _ = repo.cargar_conversacion("consultorio-demo", primera["sesion_id"])
    assert [t["rol"] for t in historial][-2:] == ["usuario", "asistente"]  # el mensaje quedó


def test_una_conversacion_normal_responde_no_derivada(cliente, monkeypatch):
    monkeypatch.setattr(agente, "obtener_proveedor", lambda: ProveedorQueRecuerda())
    assert _chat(cliente, "consultorio-demo", "hola")["derivada"] is False


def test_la_agenda_publica_muestra_el_estado_y_oculta_las_canceladas(cliente, repo, monkeypatch):
    _agendar_por_chat(cliente, monkeypatch, "consultorio-demo")
    [cita] = cliente.get("/negocios/consultorio-demo/citas").json()
    assert cita["estado"] == "por_confirmar" and "id" not in cita

    agenda = repo.agenda("consultorio-demo")
    agenda.cambiar_estado(agenda.listar()[0].id, "confirmada")
    assert cliente.get("/negocios/consultorio-demo/citas").json()[0]["estado"] == "confirmada"

    agenda.cambiar_estado(agenda.listar()[0].id, "cancelada")
    assert cliente.get("/negocios/consultorio-demo/citas").json() == []
