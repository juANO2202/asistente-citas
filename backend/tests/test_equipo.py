"""Gestión del personal desde el panel: solo el administrador, solo su negocio, solo el personal."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.cuentas import EQUIPO_MAX
from app.main import app
from app.modelos import AuditoriaDB, SesionDB

CLAVE = "clave-de-prueba-123"
NUEVA = "otra-clave-bien-larga-9"
NEGOCIO = "consultorio-demo"
OTRO = "barberia-demo"


@pytest.fixture
def admin(cuentas):
    return cuentas.crear_usuario("dueno@consultorio.test", "Dueña", "admin", CLAVE, NEGOCIO)


def _entrar(cliente, email, clave=CLAVE):
    r = cliente.post("/auth/login", json={"email": email, "clave": clave})
    assert r.status_code == 200, r.text


def _como_admin(cliente, admin):
    _entrar(cliente, admin.email)
    return cliente


def _alta(cliente, email="marta@consultorio.test", nombre="Marta", clave=CLAVE):
    return cliente.post("/panel/equipo", json={"email": email, "nombre": nombre, "clave": clave})


# ---------- lógica (Cuentas) ----------


def test_se_agrega_personal_y_puede_entrar(cuentas, admin):
    miembro = cuentas.crear_personal(NEGOCIO, " Marta@Consultorio.test ", " Marta ", CLAVE)
    assert (miembro.email, miembro.nombre, miembro.rol) == (
        "marta@consultorio.test",
        "Marta",
        "personal",
    )
    assert miembro.activo and not miembro.bloqueado and miembro.ultimo_acceso is None
    assert cuentas.autenticar("marta@consultorio.test", CLAVE) is not None


@pytest.mark.parametrize(
    "email, nombre, clave",
    [
        ("sin-arroba", "Marta", CLAVE),
        ("m@x.test", "   ", CLAVE),
        ("m@x.test", "n" * 121, CLAVE),
        ("m@x.test", "Marta", "corta"),
        ("m@x.test", "Marta", "x" * 201),
    ],
)
def test_no_se_agrega_con_datos_invalidos(cuentas, admin, email, nombre, clave):
    with pytest.raises(ValueError):
        cuentas.crear_personal(NEGOCIO, email, nombre, clave)


def test_un_correo_no_se_repite_ni_entre_negocios(cuentas, admin):
    cuentas.crear_personal(NEGOCIO, "marta@x.test", "Marta", CLAVE)
    with pytest.raises(ValueError, match="Ya existe"):
        cuentas.crear_personal(OTRO, "MARTA@x.test", "Otra", CLAVE)


def test_hay_un_tope_de_personal_por_negocio(cuentas, admin):
    for n in range(EQUIPO_MAX):
        cuentas.crear_personal(NEGOCIO, f"p{n}@x.test", f"P{n}", CLAVE)
    with pytest.raises(ValueError, match="hasta"):
        cuentas.crear_personal(NEGOCIO, "uno-mas@x.test", "Uno más", CLAVE)
    cuentas.crear_personal(OTRO, "ok@x.test", "Otro negocio", CLAVE)  # el tope es por negocio


def test_el_equipo_solo_lista_a_las_personas_del_negocio(cuentas, admin):
    cuentas.crear_personal(NEGOCIO, "marta@x.test", "Marta", CLAVE)
    cuentas.crear_usuario("barbero@x.test", "Barbero", "personal", CLAVE, OTRO)
    cuentas.crear_usuario("root@x.test", "Root", "superadmin", CLAVE)
    nombres = [m.nombre for m in cuentas.listar_equipo(NEGOCIO)]
    assert nombres == ["Dueña", "Marta"]  # el administrador primero, y nadie de otro lado


def test_dar_de_baja_impide_entrar_y_cierra_las_sesiones(cuentas, admin, repo):
    marta = cuentas.crear_personal(NEGOCIO, "marta@x.test", "Marta", CLAVE)
    token = cuentas.iniciar_sesion(cuentas.autenticar("marta@x.test", CLAVE))
    assert cuentas.usuario_de_sesion(token) is not None

    assert cuentas.cambiar_activo(NEGOCIO, marta.id, False).activo is False

    assert cuentas.usuario_de_sesion(token) is None
    assert cuentas.autenticar("marta@x.test", CLAVE) is None
    with repo._fabrica() as s:
        assert s.scalars(select(SesionDB).where(SesionDB.usuario_id == marta.id)).all() == []
    assert cuentas.cambiar_activo(NEGOCIO, marta.id, True).activo is True
    assert cuentas.autenticar("marta@x.test", CLAVE) is not None


def test_solo_se_gestiona_al_personal_del_propio_negocio(cuentas, admin):
    barbero = cuentas.crear_usuario("barbero@x.test", "Barbero", "personal", CLAVE, OTRO)
    otro_admin = cuentas.crear_usuario("jefe@x.test", "Jefe", "admin", CLAVE, NEGOCIO)
    root = cuentas.crear_usuario("root@x.test", "Root", "superadmin", CLAVE)
    for ajeno in (barbero, otro_admin, root, admin):  # de otro negocio, administradores, uno mismo
        assert cuentas.cambiar_activo(NEGOCIO, ajeno.id, False) is None
        assert cuentas.restablecer_clave(NEGOCIO, ajeno.id, NUEVA) is False
    assert cuentas.cambiar_activo(NEGOCIO, 99999, False) is None
    assert cuentas.autenticar(barbero.email, CLAVE) is not None  # nada cambió


def test_restablecer_la_clave_levanta_el_bloqueo_y_cierra_sesiones(cuentas, admin):
    marta = cuentas.crear_personal(NEGOCIO, "marta@x.test", "Marta", CLAVE)
    token = cuentas.iniciar_sesion(cuentas.autenticar("marta@x.test", CLAVE))
    for _ in range(5):
        cuentas.autenticar("marta@x.test", "mala")
    assert cuentas.listar_equipo(NEGOCIO)[1].bloqueado is True

    assert cuentas.restablecer_clave(NEGOCIO, marta.id, NUEVA) is True

    assert cuentas.usuario_de_sesion(token) is None
    assert cuentas.autenticar("marta@x.test", CLAVE) is None
    assert cuentas.autenticar("marta@x.test", NUEVA) is not None  # ya no está bloqueada
    with pytest.raises(ValueError):
        cuentas.restablecer_clave(NEGOCIO, marta.id, "corta")


def test_cambiar_la_propia_clave_conserva_solo_la_sesion_actual(cuentas, admin):
    usuario = cuentas.autenticar(admin.email, CLAVE)
    actual = cuentas.iniciar_sesion(usuario)
    otra = cuentas.iniciar_sesion(usuario)

    assert cuentas.cambiar_clave(usuario, CLAVE, NUEVA, conservar_token=actual) is True

    assert cuentas.usuario_de_sesion(actual) is not None
    assert cuentas.usuario_de_sesion(otra) is None
    assert cuentas.autenticar(admin.email, CLAVE) is None
    assert cuentas.autenticar(admin.email, NUEVA) is not None


def test_cambiar_la_clave_con_la_actual_mala_falla_y_cuenta_para_el_bloqueo(cuentas, admin):
    usuario = cuentas.autenticar(admin.email, CLAVE)
    for _ in range(5):
        assert cuentas.cambiar_clave(usuario, "no-es-esta", NUEVA) is False
    assert cuentas.autenticar(admin.email, CLAVE) is None  # bloqueada: no sirve para adivinar
    with pytest.raises(ValueError, match="distinta"):
        cuentas.cambiar_clave(usuario, CLAVE, CLAVE)
    with pytest.raises(ValueError):
        cuentas.cambiar_clave(usuario, CLAVE, "corta")


# ---------- API ----------


def test_solo_el_administrador_entra_al_equipo(cliente, cuentas, admin):
    cuentas.crear_personal(NEGOCIO, "marta@x.test", "Marta", CLAVE)
    cuentas.crear_usuario("root@x.test", "Root", "superadmin", CLAVE)
    peticiones = [
        ("get", "/panel/equipo", None),
        ("post", "/panel/equipo", {"email": "a@x.test", "nombre": "A", "clave": CLAVE}),
        ("patch", "/panel/equipo/2", {"activo": False}),
        ("post", "/panel/equipo/2/clave", {"clave": NUEVA}),
    ]
    for metodo, ruta, cuerpo in peticiones:  # sin sesión
        assert (
            getattr(TestClient(app), metodo)(
                ruta, **({"json": cuerpo} if cuerpo else {})
            ).status_code
            == 401
        )
    for correo in ("marta@x.test", "root@x.test"):  # personal y superadmin
        otro = TestClient(app)
        _entrar(otro, correo)
        for metodo, ruta, cuerpo in peticiones:
            r = getattr(otro, metodo)(ruta, **({"json": cuerpo} if cuerpo else {}))
            assert r.status_code == 403, (correo, ruta)


def test_el_administrador_ve_su_equipo_sin_claves(cliente, cuentas, admin):
    cuentas.crear_personal(NEGOCIO, "marta@x.test", "Marta", CLAVE)
    cuentas.crear_usuario("barbero@x.test", "Barbero", "personal", CLAVE, OTRO)
    r = _como_admin(cliente, admin).get("/panel/equipo")
    assert r.status_code == 200
    assert [(m["nombre"], m["rol"], m["activo"]) for m in r.json()] == [
        ("Dueña", "admin", True),
        ("Marta", "personal", True),
    ]
    assert "clave" not in r.text and "hash" not in r.text and "argon2" not in r.text


def test_el_administrador_agrega_personal_que_luego_puede_entrar(cliente, cuentas, admin):
    r = _como_admin(cliente, admin).post(
        "/panel/equipo", json={"email": "Marta@Consultorio.test", "nombre": "Marta", "clave": CLAVE}
    )
    assert r.status_code == 201
    assert r.json()["rol"] == "personal" and r.json()["email"] == "marta@consultorio.test"
    assert CLAVE not in r.text

    marta = TestClient(app)
    _entrar(marta, "marta@consultorio.test")
    assert marta.get("/panel/conversaciones").status_code == 200  # ve la bandeja
    assert marta.get("/panel/negocio").status_code == 403  # pero no lo del dueño


def test_no_se_puede_crear_un_administrador_desde_el_panel(cliente, cuentas, admin):
    r = _como_admin(cliente, admin).post(
        "/panel/equipo",
        json={"email": "x@x.test", "nombre": "X", "clave": CLAVE, "rol": "admin"},
    )
    assert r.status_code == 201 and r.json()["rol"] == "personal"  # el rol no se elige


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"email": "sin-arroba", "nombre": "A", "clave": CLAVE},
        {"email": "a@x.test", "nombre": "", "clave": CLAVE},
        {"email": "a@x.test", "nombre": "A", "clave": "corta"},
        {"nombre": "A", "clave": CLAVE},
    ],
)
def test_la_api_rechaza_altas_invalidas(cliente, cuentas, admin, cuerpo):
    assert _como_admin(cliente, admin).post("/panel/equipo", json=cuerpo).status_code in (422,)


def test_un_correo_repetido_da_un_error_claro(cliente, cuentas, admin):
    _como_admin(cliente, admin)
    assert _alta(cliente).status_code == 201
    r = _alta(cliente)
    assert r.status_code == 422 and "Ya existe" in r.json()["detail"]


def test_dar_de_baja_desde_la_api_saca_a_la_persona(cliente, cuentas, admin):
    _como_admin(cliente, admin)
    marta = _alta(cliente).json()
    sesion_marta = TestClient(app)
    _entrar(sesion_marta, "marta@consultorio.test")

    r = cliente.patch(f"/panel/equipo/{marta['id']}", json={"activo": False})
    assert r.status_code == 200 and r.json()["activo"] is False
    assert sesion_marta.get("/panel/conversaciones").status_code == 401  # su sesión murió
    assert (
        TestClient(app)
        .post("/auth/login", json={"email": "marta@consultorio.test", "clave": CLAVE})
        .status_code
        == 401
    )
    assert cliente.patch(f"/panel/equipo/{marta['id']}", json={"activo": True}).json()["activo"]


def test_un_administrador_no_toca_a_otro_negocio_ni_a_si_mismo(cliente, cuentas, admin):
    barbero = cuentas.crear_usuario("barbero@x.test", "Barbero", "personal", CLAVE, OTRO)
    _como_admin(cliente, admin)
    for ajeno in (barbero.id, admin.id):
        assert cliente.patch(f"/panel/equipo/{ajeno}", json={"activo": False}).status_code == 404
        assert (
            cliente.post(f"/panel/equipo/{ajeno}/clave", json={"clave": NUEVA}).status_code == 404
        )
    assert cuentas.autenticar(barbero.email, CLAVE) is not None
    assert cliente.get("/auth/yo").status_code == 200  # sigue dentro


def test_restablecer_la_clave_desde_la_api(cliente, cuentas, admin):
    _como_admin(cliente, admin)
    marta = _alta(cliente).json()
    r = cliente.post(f"/panel/equipo/{marta['id']}/clave", json={"clave": NUEVA})
    assert r.status_code == 204 and r.content == b""
    assert (
        cliente.post(f"/panel/equipo/{marta['id']}/clave", json={"clave": "corta"}).status_code
        == 422
    )
    assert cuentas.autenticar("marta@consultorio.test", NUEVA) is not None


def test_un_post_desde_otro_sitio_se_rechaza(cliente, cuentas, admin):
    _como_admin(cliente, admin)
    malo = {"Origin": "https://malo.example"}
    r = cliente.post(
        "/panel/equipo", json={"email": "a@x.test", "nombre": "A", "clave": CLAVE}, headers=malo
    )
    assert r.status_code == 403
    assert len(cuentas.listar_equipo(NEGOCIO)) == 1


def test_lo_que_hace_el_administrador_queda_auditado_sin_claves(cliente, cuentas, admin, repo):
    _como_admin(cliente, admin)
    marta = _alta(cliente).json()
    cliente.post(f"/panel/equipo/{marta['id']}/clave", json={"clave": NUEVA})
    cliente.patch(f"/panel/equipo/{marta['id']}", json={"activo": False})
    with repo._fabrica() as s:
        filas = s.scalars(select(AuditoriaDB).where(AuditoriaDB.accion.like("equipo.%"))).all()
        acciones = sorted(f.accion for f in filas)
        texto = " ".join(f"{f.accion} {f.objeto} {f.detalle}" for f in filas)
    assert acciones == ["equipo.crear", "equipo.desactivar", "equipo.restablecer_clave"]
    assert CLAVE not in texto and NUEVA not in texto


def test_cada_persona_cambia_su_clave_desde_la_api(cliente, cuentas, admin):
    _como_admin(cliente, admin)
    otra_sesion = TestClient(app)
    _entrar(otra_sesion, admin.email)

    mala = cliente.post("/auth/clave", json={"actual": "no-es-esta", "nueva": NUEVA})
    assert mala.status_code == 400 and "actual" in mala.json()["detail"]
    corta = cliente.post("/auth/clave", json={"actual": CLAVE, "nueva": "corta"})
    assert corta.status_code == 422

    ok = cliente.post("/auth/clave", json={"actual": CLAVE, "nueva": NUEVA})
    assert ok.status_code == 204
    assert cliente.get("/auth/yo").status_code == 200  # esta sesión sigue
    assert otra_sesion.get("/auth/yo").status_code == 401  # la otra se cerró
    assert cuentas.autenticar(admin.email, CLAVE) is None
    assert cuentas.autenticar(admin.email, NUEVA) is not None


def test_cambiar_la_clave_exige_sesion(cliente):
    r = TestClient(app).post("/auth/clave", json={"actual": CLAVE, "nueva": NUEVA})
    assert r.status_code == 401
