from datetime import timedelta

import pytest
from sqlalchemy import select

from app.config import settings
from app.modelos import SesionDB, UsuarioDB

CLAVE = "clave-de-prueba-123"


def _crear(cuentas, email="Ana@Consultorio.test", rol="admin", negocio="consultorio-demo"):
    return cuentas.crear_usuario(email, "Ana", rol, CLAVE, negocio)


def test_el_correo_se_guarda_en_minusculas_y_la_clave_hasheada(cuentas, repo):
    _crear(cuentas)
    with repo._fabrica() as sesion:
        fila = sesion.scalar(select(UsuarioDB))
    assert fila.email == "ana@consultorio.test"
    assert fila.clave_hash.startswith("$argon2") and CLAVE not in fila.clave_hash


@pytest.mark.parametrize(
    ("email", "rol", "negocio", "clave"),
    [
        ("sin-arroba", "admin", "consultorio-demo", CLAVE),
        ("a@b.test", "jefe", "consultorio-demo", CLAVE),
        ("a@b.test", "admin", None, CLAVE),  # admin sin negocio
        ("a@b.test", "superadmin", "consultorio-demo", CLAVE),  # superadmin con negocio
        ("a@b.test", "admin", "no-existe", CLAVE),
        ("a@b.test", "admin", "consultorio-demo", "corta"),
    ],
)
def test_no_se_crean_cuentas_invalidas(cuentas, email, rol, negocio, clave):
    with pytest.raises(ValueError):
        cuentas.crear_usuario(email, "X", rol, clave, negocio)


def test_no_se_repite_un_correo(cuentas):
    _crear(cuentas)
    with pytest.raises(ValueError, match="Ya existe"):
        _crear(cuentas, email="ANA@consultorio.test")


def test_el_superadmin_no_tiene_negocio(cuentas):
    usuario = cuentas.crear_usuario("root@plataforma.test", "Root", "superadmin", CLAVE)
    assert usuario.negocio_slug is None


def test_autenticar_acepta_la_clave_correcta_sin_importar_mayusculas_del_correo(cuentas):
    _crear(cuentas)
    assert cuentas.autenticar("ANA@consultorio.test", CLAVE).rol == "admin"


def test_autenticar_rechaza_clave_mala_y_correo_desconocido(cuentas):
    _crear(cuentas)
    assert cuentas.autenticar("ana@consultorio.test", "otra-clave-123") is None
    assert cuentas.autenticar("nadie@consultorio.test", CLAVE) is None


def test_tras_varios_fallos_la_cuenta_se_bloquea_incluso_con_la_clave_buena(cuentas, reloj):
    _crear(cuentas)
    for _ in range(settings.max_intentos_login):
        assert cuentas.autenticar("ana@consultorio.test", "mala-clave-123") is None
    assert cuentas.autenticar("ana@consultorio.test", CLAVE) is None  # bloqueada

    reloj.ahora += timedelta(minutes=settings.bloqueo_login_minutos, seconds=1)
    assert cuentas.autenticar("ana@consultorio.test", CLAVE) is not None  # pasó el bloqueo


def test_un_acierto_reinicia_los_fallos(cuentas):
    _crear(cuentas)
    for _ in range(settings.max_intentos_login - 1):
        cuentas.autenticar("ana@consultorio.test", "mala-clave-123")
    assert cuentas.autenticar("ana@consultorio.test", CLAVE) is not None
    cuentas.autenticar("ana@consultorio.test", "mala-clave-123")
    assert cuentas.autenticar("ana@consultorio.test", CLAVE) is not None  # no quedó bloqueada


def test_una_cuenta_desactivada_no_entra(cuentas, repo):
    _crear(cuentas)
    with repo._fabrica() as sesion:
        sesion.scalar(select(UsuarioDB)).activo = False
        sesion.commit()
    assert cuentas.autenticar("ana@consultorio.test", CLAVE) is None


def test_la_sesion_guarda_solo_el_hash_del_token(cuentas, repo):
    token = cuentas.iniciar_sesion(_crear(cuentas))
    with repo._fabrica() as sesion:
        guardado = sesion.scalar(select(SesionDB.token_hash))
    assert guardado != token and token not in guardado
    assert cuentas.usuario_de_sesion(token).email == "ana@consultorio.test"


def test_la_sesion_vence_y_se_puede_cerrar(cuentas, reloj):
    usuario = _crear(cuentas)
    vence = cuentas.iniciar_sesion(usuario)
    reloj.ahora += timedelta(hours=settings.sesion_horas, seconds=1)
    assert cuentas.usuario_de_sesion(vence) is None

    token = cuentas.iniciar_sesion(usuario)
    cuentas.cerrar_sesion(token)
    assert cuentas.usuario_de_sesion(token) is None
    assert cuentas.usuario_de_sesion("token-inventado") is None


def test_sembrar_demo_solo_funciona_en_desarrollo(cuentas, tmp_path, monkeypatch):
    archivo = tmp_path / "demo.json"
    archivo.write_text(
        '[{"email":"a@demo.test","nombre":"A","rol":"admin","negocio":"consultorio-demo",'
        f'"clave":"{CLAVE}"}}]',
        encoding="utf-8",
    )
    monkeypatch.setattr(settings, "entorno", "produccion")
    assert cuentas.sembrar_demo(archivo) == []
    monkeypatch.setattr(settings, "entorno", "desarrollo")
    assert cuentas.sembrar_demo(archivo) == ["a@demo.test"]
    assert cuentas.sembrar_demo(archivo) == []  # no duplica
