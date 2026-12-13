from datetime import date, timedelta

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
