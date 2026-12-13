"""Acceso a negocios y citas en la base de datos.

Toda consulta de citas se filtra por el negocio: un negocio nunca ve datos de otro.
Cada método abre una sesión corta, así no queda ninguna transacción abierta mientras el
agente espera al proveedor de IA.
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.modelos import CitaDB, NegocioDB
from app.negocio import Cita, Negocio, desde_json

_CAMPOS_NEGOCIO = [c.name for c in NegocioDB.__table__.columns]


def _a_negocio(fila: NegocioDB) -> Negocio:
    return desde_json({campo: getattr(fila, campo) for campo in _CAMPOS_NEGOCIO})


class AgendaDB:
    """Agenda de un negocio guardada en la base de datos."""

    def __init__(self, fabrica: sessionmaker[Session], slug: str):
        self._fabrica = fabrica
        self._slug = slug

    def horas_libres(self, dia: date, negocio: Negocio) -> list[str]:
        with self._fabrica() as sesion:
            ocupadas = set(
                sesion.scalars(
                    select(CitaDB.hora).where(
                        CitaDB.negocio_slug == self._slug, CitaDB.fecha == dia
                    )
                )
            )
        return [h for h in negocio.horas_del_dia(dia) if h not in ocupadas]

    def agendar(self, cita: Cita) -> bool:
        """Guarda la cita. Devuelve False si esa hora ya estaba ocupada."""
        with self._fabrica() as sesion:
            sesion.add(
                CitaDB(
                    negocio_slug=self._slug,
                    nombre=cita.nombre,
                    telefono=cita.telefono,
                    fecha=date.fromisoformat(cita.fecha),
                    hora=cita.hora,
                    motivo=cita.motivo,
                )
            )
            try:
                sesion.commit()
            except IntegrityError:
                sesion.rollback()
                return False
        return True

    def listar(self) -> list[Cita]:
        with self._fabrica() as sesion:
            filas = sesion.scalars(
                select(CitaDB)
                .where(CitaDB.negocio_slug == self._slug)
                .order_by(CitaDB.fecha, CitaDB.hora)
            )
            return [
                Cita(f.nombre, f.telefono, f.fecha.isoformat(), f.hora, f.motivo) for f in filas
            ]


class Repositorio:
    def __init__(self, fabrica: sessionmaker[Session]):
        self._fabrica = fabrica

    def listar_negocios(self) -> list[Negocio]:
        with self._fabrica() as sesion:
            filas = sesion.scalars(select(NegocioDB).order_by(NegocioDB.slug))
            return [_a_negocio(f) for f in filas]

    def obtener_negocio(self, slug: str) -> Negocio | None:
        with self._fabrica() as sesion:
            fila = sesion.get(NegocioDB, slug)
            return _a_negocio(fila) if fila else None

    def agenda(self, slug: str) -> AgendaDB:
        return AgendaDB(self._fabrica, slug)

    def sembrar(self, negocios: dict[str, dict], actualizar: bool = False) -> list[str]:
        """Carga negocios desde sus JSON. Devuelve los slugs insertados o actualizados.

        Por defecto solo agrega los que faltan, para no pisar lo que se haya editado en la
        base. Con `actualizar=True` el JSON sobrescribe la fila existente.
        """
        tocados: list[str] = []
        with self._fabrica() as sesion:
            for slug, datos in negocios.items():
                datos = {campo: datos[campo] for campo in _CAMPOS_NEGOCIO if campo in datos}
                fila = sesion.get(NegocioDB, slug)
                if fila is None:
                    sesion.add(NegocioDB(**datos))
                elif actualizar:
                    for campo, valor in datos.items():
                        setattr(fila, campo, valor)
                else:
                    continue
                tocados.append(slug)
            sesion.commit()
        return tocados
