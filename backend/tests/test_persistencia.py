from datetime import date, timedelta

import pytest

from app.negocio import Cita, leer_jsons


def _lunes() -> date:
    d = date.today() + timedelta(days=1)
    while d.weekday() != 0:
        d += timedelta(days=1)
    return d


def _cita(hora: str = "10:00") -> Cita:
    return Cita("Ana", "0999999999", _lunes().isoformat(), hora, "limpieza")


def test_los_negocios_sembrados_son_los_de_los_json(repo):
    esperados = set(leer_jsons())
    assert {n.slug for n in repo.listar_negocios()} == esperados
    consultorio = repo.obtener_negocio("consultorio-demo")
    assert consultorio.horas_del_dia(_lunes())[0] == "09:00"
    assert repo.obtener_negocio("no-existe") is None


def test_sembrar_no_pisa_lo_editado_salvo_que_se_pida(repo):
    datos = leer_jsons()
    editado = {**datos["barberia-demo"], "nombre": "Nombre editado"}
    assert repo.sembrar({"barberia-demo": editado}, actualizar=True) == ["barberia-demo"]
    assert repo.obtener_negocio("barberia-demo").nombre == "Nombre editado"

    assert repo.sembrar(datos) == []  # ya existen todos: no se toca nada
    assert repo.obtener_negocio("barberia-demo").nombre == "Nombre editado"


def test_no_se_puede_reservar_dos_veces_la_misma_hora(repo):
    agenda = repo.agenda("consultorio-demo")
    assert agenda.agendar(_cita()) is True
    assert agenda.agendar(_cita()) is False
    assert len(agenda.listar()) == 1


def test_la_hora_ocupada_deja_de_estar_libre(repo):
    negocio = repo.obtener_negocio("consultorio-demo")
    agenda = repo.agenda("consultorio-demo")
    assert "10:00" in agenda.horas_libres(_lunes(), negocio)
    agenda.agendar(_cita())
    assert "10:00" not in agenda.horas_libres(_lunes(), negocio)


def test_dos_negocios_pueden_tener_la_misma_hora(repo):
    assert repo.agenda("consultorio-demo").agendar(_cita()) is True
    assert repo.agenda("barberia-demo").agendar(_cita()) is True
    assert len(repo.agenda("consultorio-demo").listar()) == 1
    assert len(repo.agenda("barberia-demo").listar()) == 1


def test_las_citas_se_listan_ordenadas(repo):
    agenda = repo.agenda("consultorio-demo")
    agenda.agendar(_cita("11:00"))
    agenda.agendar(_cita("09:00"))
    assert [c.hora for c in agenda.listar()] == ["09:00", "11:00"]


def test_una_cita_nueva_nace_por_confirmar(repo):
    repo.agenda("consultorio-demo").agendar(_cita())
    assert repo.agenda("consultorio-demo").listar()[0].estado == "por_confirmar"


def test_el_personal_confirma_y_cancela(repo):
    agenda = repo.agenda("consultorio-demo")
    agenda.agendar(_cita())
    cita_id = agenda.listar()[0].id

    assert agenda.cambiar_estado(cita_id, "confirmada") is True
    assert agenda.listar()[0].estado == "confirmada"
    assert agenda.cambiar_estado(cita_id, "cancelada") is True
    assert agenda.listar() == []
    assert agenda.listar(incluir_canceladas=True)[0].estado == "cancelada"


def test_una_cita_cancelada_libera_su_hora(repo):
    negocio = repo.obtener_negocio("consultorio-demo")
    agenda = repo.agenda("consultorio-demo")
    agenda.agendar(_cita())
    agenda.cambiar_estado(agenda.listar()[0].id, "cancelada")

    assert "10:00" in agenda.horas_libres(_lunes(), negocio)
    assert agenda.agendar(_cita()) is True


def test_no_se_reactiva_una_cancelada_si_otro_tomo_la_hora(repo):
    agenda = repo.agenda("consultorio-demo")
    agenda.agendar(_cita())
    vieja = agenda.listar()[0].id
    agenda.cambiar_estado(vieja, "cancelada")
    agenda.agendar(_cita())  # otro cliente toma la hora

    assert agenda.cambiar_estado(vieja, "por_confirmar") is False


def test_cambiar_estado_respeta_al_negocio_y_valida(repo):
    repo.agenda("consultorio-demo").agendar(_cita())
    cita_id = repo.agenda("consultorio-demo").listar()[0].id

    assert repo.agenda("barberia-demo").cambiar_estado(cita_id, "cancelada") is False
    assert repo.agenda("consultorio-demo").listar()[0].estado == "por_confirmar"
    with pytest.raises(ValueError):
        repo.agenda("consultorio-demo").cambiar_estado(cita_id, "inventado")
