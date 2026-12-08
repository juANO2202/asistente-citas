from fastapi.testclient import TestClient

from app.main import app

cliente = TestClient(app)


def test_lista_los_negocios_sin_exponer_su_informacion_interna():
    r = cliente.get("/negocios")
    assert r.status_code == 200
    datos = r.json()
    assert {n["slug"] for n in datos} >= {"consultorio-demo", "barberia-demo"}
    assert all("info" not in n and "horario" not in n for n in datos)


def test_negocio_inexistente_da_404():
    assert cliente.get("/negocios/no-existe").status_code == 404
    assert cliente.get("/negocios/no-existe/citas").status_code == 404
    assert cliente.post("/negocios/no-existe/chat", json={"mensaje": "hola"}).status_code == 404


def test_el_mensaje_se_valida():
    assert cliente.post("/negocios/barberia-demo/chat", json={"mensaje": ""}).status_code == 422
    largo = {"mensaje": "x" * 1001}
    assert cliente.post("/negocios/barberia-demo/chat", json=largo).status_code == 422
