from datetime import date, timedelta

from sqlalchemy import select

from app.config import settings
from app.modelos import AuditoriaDB
from app.negocio import Cita

CLAVE = "clave-de-prueba-123"


def _lunes() -> str:
    d = date.today() + timedelta(days=1)
    while d.weekday() != 0:
        d += timedelta(days=1)
    return d.isoformat()


def _cita(hora="10:00", nombre="Ana Cliente"):
    return Cita(nombre, "0991112233", _lunes(), hora, "limpieza")


def _entrar(
    cliente, cuentas, email="admin@consultorio.test", rol="admin", negocio="consultorio-demo"
):
    cuentas.crear_usuario(email, "Admin", rol, CLAVE, negocio)
    r = cliente.post("/auth/login", json={"email": email, "clave": CLAVE})
    assert r.status_code == 200, r.text
    return r


def test_login_correcto_entrega_una_cookie_httponly(cliente, cuentas):
    r = _entrar(cliente, cuentas)
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert r.json() == {
        "email": "admin@consultorio.test",
        "nombre": "Admin",
        "rol": "admin",
        "negocio_slug": "consultorio-demo",
    }
    assert "clave" not in r.text and "hash" not in r.text


def test_en_produccion_la_cookie_exige_https(cliente, cuentas, monkeypatch):
    monkeypatch.setattr(settings, "entorno", "produccion")
    cuentas.crear_usuario("a@b.test", "A", "admin", CLAVE, "consultorio-demo")
    r = cliente.post("/auth/login", json={"email": "a@b.test", "clave": CLAVE})
    assert "secure" in r.headers["set-cookie"].lower()


def test_login_fallido_da_el_mismo_error_exista_o_no_el_correo(cliente, cuentas):
    cuentas.crear_usuario("a@b.test", "A", "admin", CLAVE, "consultorio-demo")
    mala = cliente.post("/auth/login", json={"email": "a@b.test", "clave": "otra-clave-123"})
    desconocida = cliente.post("/auth/login", json={"email": "x@b.test", "clave": CLAVE})
    assert mala.status_code == desconocida.status_code == 401
    assert mala.json() == desconocida.json()
    assert "set-cookie" not in mala.headers


def test_quien_soy_exige_sesion_y_logout_la_cierra(cliente, cuentas):
    assert cliente.get("/auth/yo").status_code == 401
    _entrar(cliente, cuentas)
    assert cliente.get("/auth/yo").json()["rol"] == "admin"

    assert cliente.post("/auth/logout").status_code == 204
    assert cliente.get("/auth/yo").status_code == 401


def test_el_panel_exige_sesion(cliente):
    assert cliente.get("/panel/citas").status_code == 401
    assert cliente.post("/panel/citas/1/estado", json={"estado": "confirmada"}).status_code == 401


def test_el_superadmin_no_entra_a_las_citas_de_un_negocio(cliente, cuentas):
    cuentas.crear_usuario("root@p.test", "Root", "superadmin", CLAVE)
    cliente.post("/auth/login", json={"email": "root@p.test", "clave": CLAVE})
    assert cliente.get("/panel/citas").status_code == 403


def test_el_panel_muestra_las_citas_con_telefono_solo_de_su_negocio(cliente, cuentas, repo):
    repo.agenda("consultorio-demo").agendar(_cita())
    repo.agenda("barberia-demo").agendar(_cita(nombre="Cliente Ajeno"))
    _entrar(cliente, cuentas)

    citas = cliente.get("/panel/citas").json()
    assert [c["nombre"] for c in citas] == ["Ana Cliente"]
    assert citas[0]["telefono"] == "0991112233" and isinstance(citas[0]["id"], int)


def test_confirmar_y_cancelar_deja_rastro_de_auditoria(cliente, cuentas, repo):
    repo.agenda("consultorio-demo").agendar(_cita())
    cita_id = repo.agenda("consultorio-demo").listar()[0].id
    _entrar(cliente, cuentas, rol="personal")

    r = cliente.post(f"/panel/citas/{cita_id}/estado", json={"estado": "confirmada"})
    assert r.status_code == 200 and r.json()["estado"] == "confirmada"
    cliente.post(f"/panel/citas/{cita_id}/estado", json={"estado": "cancelada"})
    assert cliente.get("/panel/citas").json() == []  # las canceladas se ocultan por defecto
    assert len(cliente.get("/panel/citas?incluir_canceladas=true").json()) == 1

    with repo._fabrica() as sesion:
        filas = sesion.scalars(select(AuditoriaDB).order_by(AuditoriaDB.id)).all()
    assert [f.accion for f in filas] == ["cita.confirmada", "cita.cancelada"]
    assert filas[0].objeto == f"cita:{cita_id}" and filas[0].negocio_slug == "consultorio-demo"
    assert filas[1].detalle == {"desde": "confirmada", "hasta": "cancelada"}


def test_repetir_el_mismo_estado_no_ensucia_la_auditoria(cliente, cuentas, repo):
    repo.agenda("consultorio-demo").agendar(_cita())
    cita_id = repo.agenda("consultorio-demo").listar()[0].id
    _entrar(cliente, cuentas)
    cliente.post(f"/panel/citas/{cita_id}/estado", json={"estado": "por_confirmar"})
    with repo._fabrica() as sesion:
        assert sesion.scalars(select(AuditoriaDB)).all() == []


def test_no_se_toca_la_cita_de_otro_negocio(cliente, cuentas, repo):
    repo.agenda("barberia-demo").agendar(_cita(nombre="Cliente Ajeno"))
    ajena = repo.agenda("barberia-demo").listar()[0].id
    _entrar(cliente, cuentas)  # admin del consultorio

    r = cliente.post(f"/panel/citas/{ajena}/estado", json={"estado": "cancelada"})
    assert r.status_code == 404
    assert repo.agenda("barberia-demo").listar()[0].estado == "por_confirmar"


def test_estado_invalido_o_inexistente(cliente, cuentas, repo):
    repo.agenda("consultorio-demo").agendar(_cita())
    cita_id = repo.agenda("consultorio-demo").listar()[0].id
    _entrar(cliente, cuentas)
    assert cliente.post(f"/panel/citas/{cita_id}/estado", json={"estado": "x"}).status_code == 422
    assert (
        cliente.post("/panel/citas/9999/estado", json={"estado": "confirmada"}).status_code == 404
    )


def test_reactivar_una_cancelada_cuya_hora_ya_se_tomo_da_409(cliente, cuentas, repo):
    agenda = repo.agenda("consultorio-demo")
    agenda.agendar(_cita())
    vieja = agenda.listar()[0].id
    _entrar(cliente, cuentas)
    cliente.post(f"/panel/citas/{vieja}/estado", json={"estado": "cancelada"})
    agenda.agendar(_cita(nombre="Otro Cliente"))

    r = cliente.post(f"/panel/citas/{vieja}/estado", json={"estado": "por_confirmar"})
    assert r.status_code == 409


def test_un_post_desde_otro_sitio_se_rechaza_aunque_lleve_la_cookie(cliente, cuentas):
    _entrar(cliente, cuentas)
    r = cliente.post("/auth/logout", headers={"Origin": "https://sitio-malicioso.example"})
    assert r.status_code == 403
    assert cliente.get("/auth/yo").status_code == 200  # la sesión sigue viva

    permitido = cliente.post("/auth/logout", headers={"Origin": settings.origenes_permitidos[0]})
    assert permitido.status_code == 204


def test_el_chat_publico_sigue_sin_pedir_sesion(cliente):
    assert cliente.get("/negocios").status_code == 200
    assert cliente.get("/negocios/consultorio-demo/citas").status_code == 200
