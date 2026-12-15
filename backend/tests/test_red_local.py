"""Probar desde el celular: la IP de la PC en la red local vale como origen, solo en desarrollo."""

import pytest

from app.config import origen_permitido, settings

CLAVE = "clave-de-prueba-123"


@pytest.mark.parametrize(
    "origen",
    [
        "http://localhost:3000",
        "http://192.168.1.8:3000",
        "http://192.168.100.250:3000",
        "http://10.0.0.5:3000",
        "http://172.16.0.9:3000",
        "http://172.31.255.1:3000",
    ],
)
def test_en_desarrollo_valen_localhost_y_las_ips_de_la_red_local(origen):
    assert origen_permitido(origen)


@pytest.mark.parametrize(
    "origen",
    [
        "http://8.8.8.8:3000",  # una IP pública
        "http://172.32.0.1:3000",  # fuera del rango privado 172.16-31
        "http://172.15.0.1:3000",
        "http://192.168.1.8:4000",  # otro puerto
        "https://192.168.1.8:3000",  # otro esquema
        "http://192.168.1.8.malo.example:3000",  # un dominio que solo empieza como una IP
        "http://malo.example:3000",
        "http://192.168.1.8:3000/",  # un origen nunca lleva ruta
        "http://192.168.1.8:3000@malo.example",
        "null",
        "",
    ],
)
def test_no_vale_nada_que_no_sea_la_red_local_del_frontend(origen):
    assert not origen_permitido(origen)


def test_en_produccion_solo_valen_los_origenes_configurados(monkeypatch):
    monkeypatch.setattr(settings, "entorno", "produccion")
    assert origen_permitido("http://localhost:3000")
    assert not origen_permitido("http://192.168.1.8:3000")


def test_se_puede_apagar_la_red_local_en_desarrollo(monkeypatch):
    monkeypatch.setattr(settings, "origenes_red_local", False)
    assert not origen_permitido("http://192.168.1.8:3000")
    assert origen_permitido("http://localhost:3000")


def test_un_post_desde_la_ip_de_la_pc_entra_pero_desde_otro_sitio_no(cliente, cuentas):
    cuentas.crear_usuario("dueno@x.test", "Dueña", "admin", CLAVE, "consultorio-demo")
    datos = {"email": "dueno@x.test", "clave": CLAVE}
    desde_el_celular = {"Origin": "http://192.168.1.8:3000"}
    assert cliente.post("/auth/login", json=datos, headers=desde_el_celular).status_code == 200
    desde_afuera = {"Origin": "http://8.8.8.8:3000"}
    assert cliente.post("/auth/login", json=datos, headers=desde_afuera).status_code == 403
