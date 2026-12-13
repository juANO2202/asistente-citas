"""Acceso a negocios y citas en la base de datos.

Toda consulta de citas se filtra por el negocio: un negocio nunca ve datos de otro.
Cada método abre una sesión corta, así no queda ninguna transacción abierta mientras el
agente espera al proveedor de IA.
"""

from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app import metricas
from app.modelos import (
    ESTADOS_CITA,
    CanalWhatsappDB,
    CitaDB,
    ConversacionDB,
    MensajeDB,
    NegocioDB,
    WhatsappRecibidoDB,
)
from app.negocio import Cita, Negocio, desde_json
from app.proveedores import crudo_a_json, crudo_desde_json
from app.proveedores.base import Llamada, Resultado

_CAMPOS_NEGOCIO = [c.name for c in NegocioDB.__table__.columns]
CAMPOS_EDITABLES = frozenset(
    {
        "nombre",
        "saludo",
        "sugerencias",
        "info",
        "reglas_extra",
        "duracion_min",
        "servicios",
        "horario",
    }
)


def _a_negocio(fila: NegocioDB) -> Negocio:
    return desde_json({campo: getattr(fila, campo) for campo in _CAMPOS_NEGOCIO})


class ConflictoConversacion(Exception):
    """La conversación cambió mientras se generaba la respuesta (otra petición escribió antes)."""


def _a_fila(orden: int, turno: dict[str, Any]) -> dict[str, Any]:
    return {
        "orden": orden,
        "rol": turno["rol"],
        "texto": turno.get("texto", ""),
        "llamadas": [vars(c) for c in turno["llamadas"]] if turno.get("llamadas") else None,
        "resultados": [vars(r) for r in turno["resultados"]] if turno.get("resultados") else None,
        "crudo": crudo_a_json(turno.get("crudo")),
        "autor_id": turno.get("autor_id"),
    }


def _a_turno(fila: MensajeDB) -> dict[str, Any]:
    if fila.rol == "usuario":
        return {"rol": "usuario", "texto": fila.texto}
    if fila.rol == "asistente":
        return {
            "rol": "asistente",
            "texto": fila.texto,
            "llamadas": [Llamada(**c) for c in fila.llamadas or []],
            "crudo": crudo_desde_json(fila.crudo),
        }
    if fila.rol == "persona":
        return {"rol": "persona", "texto": fila.texto, "autor_id": fila.autor_id}
    return {"rol": "herramienta", "resultados": [Resultado(**r) for r in fila.resultados or []]}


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
                        CitaDB.negocio_slug == self._slug,
                        CitaDB.fecha == dia,
                        CitaDB.estado != "cancelada",  # una cita cancelada libera su hora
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

    def listar(self, incluir_canceladas: bool = False) -> list[Cita]:
        consulta = select(CitaDB).where(CitaDB.negocio_slug == self._slug)
        if not incluir_canceladas:
            consulta = consulta.where(CitaDB.estado != "cancelada")
        with self._fabrica() as sesion:
            filas = sesion.scalars(consulta.order_by(CitaDB.fecha, CitaDB.hora))
            return [
                Cita(f.nombre, f.telefono, f.fecha.isoformat(), f.hora, f.motivo, f.estado, f.id)
                for f in filas
            ]

    def cambiar_estado(self, cita_id: int, estado: str) -> bool:
        """Confirma, cancela o reactiva una cita de este negocio (lo hace el personal).

        Devuelve False si la cita no existe en este negocio o si, al reactivar una cancelada,
        su hora ya la tomó otro cliente.
        """
        if estado not in ESTADOS_CITA:
            raise ValueError(f"Estado de cita desconocido: {estado!r}")
        with self._fabrica() as sesion:
            fila = sesion.scalar(
                select(CitaDB).where(CitaDB.id == cita_id, CitaDB.negocio_slug == self._slug)
            )
            if fila is None:
                return False
            fila.estado = estado
            try:
                sesion.commit()
            except IntegrityError:
                sesion.rollback()
                return False
        return True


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

    def actualizar_negocio(self, slug: str, cambios: dict[str, Any]) -> bool:
        """Guarda lo que editó el administrador. Solo toca los campos editables."""
        with self._fabrica() as sesion:
            fila = sesion.get(NegocioDB, slug)
            if fila is None:
                return False
            for campo, valor in cambios.items():
                if campo not in CAMPOS_EDITABLES:
                    raise ValueError(f"Campo no editable: {campo}")
                setattr(fila, campo, valor)
            sesion.commit()
            return True

    def resumen(self, slug: str, hoy: date) -> dict:
        return metricas.resumen(self._fabrica, slug, hoy)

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

    def cargar_conversacion(
        self, slug: str, sesion_id: str
    ) -> tuple[list[dict[str, Any]], bool] | None:
        """Historial neutral y si está derivada a una persona; None si no existe en ese negocio."""
        with self._fabrica() as sesion:
            estado = sesion.scalar(
                select(ConversacionDB.estado).where(
                    ConversacionDB.id == sesion_id, ConversacionDB.negocio_slug == slug
                )
            )
            if estado is None:
                return None
            filas = sesion.scalars(
                select(MensajeDB)
                .where(MensajeDB.conversacion_id == sesion_id)
                .order_by(MensajeDB.orden)
            )
            return [_a_turno(f) for f in filas], estado == "derivada"

    def cargar_historial(self, slug: str, sesion_id: str) -> list[dict[str, Any]] | None:
        """Solo el historial de una conversación de ese negocio, o None si no existe."""
        cargada = self.cargar_conversacion(slug, sesion_id)
        return None if cargada is None else cargada[0]

    def guardar_turnos(
        self,
        slug: str,
        sesion_id: str,
        turnos: list[dict[str, Any]],
        desde: int,
        derivar_motivo: str | None = None,
        canal: str = "web",
        contacto: str | None = None,
        contacto_nombre: str | None = None,
    ) -> None:
        """Agrega los turnos nuevos al final de la conversación, creándola si hace falta.

        `canal`, `contacto` y `contacto_nombre` solo se usan al crearla.

        Con `derivar_motivo` la conversación pasa a "derivada": espera a una persona.

        `desde` es cuántos turnos tenía la conversación al leerla. Si otra petición escribió
        mientras tanto, lanza ConflictoConversacion en vez de mezclar los dos historiales.
        """
        with self._fabrica() as sesion:
            conv = sesion.scalar(
                select(ConversacionDB)
                .where(ConversacionDB.id == sesion_id, ConversacionDB.negocio_slug == slug)
                .with_for_update()
            )
            if conv is None:
                if desde != 0:
                    raise ConflictoConversacion
                conv = ConversacionDB(
                    id=sesion_id,
                    negocio_slug=slug,
                    canal=canal,
                    contacto=contacto,
                    contacto_nombre=(contacto_nombre or "")[:120] or None,
                )
                sesion.add(conv)
                try:
                    sesion.flush()  # falla si ese id ya es de la conversación de otro negocio
                except IntegrityError as error:
                    sesion.rollback()
                    raise ConflictoConversacion from error
            else:
                actuales = sesion.scalar(
                    select(func.count()).where(MensajeDB.conversacion_id == sesion_id)
                )
                if actuales != desde:
                    raise ConflictoConversacion
            for i, turno in enumerate(turnos):
                sesion.add(MensajeDB(conversacion_id=sesion_id, **_a_fila(desde + i, turno)))
            conv.actualizada_en = func.now()
            if derivar_motivo is not None and conv.estado != "derivada":
                conv.estado = "derivada"
                conv.derivada_en = func.now()
                conv.motivo_derivacion = derivar_motivo[:300]
                conv.resuelta_en = None
                conv.resuelta_por_id = None
            try:
                sesion.commit()
            except IntegrityError as error:
                sesion.rollback()
                raise ConflictoConversacion from error

    # ---- WhatsApp ----

    def vincular_whatsapp(self, slug: str, phone_number_id: str) -> None:
        """Asocia el número de WhatsApp Business (su id en Meta) a un negocio."""
        phone_number_id = phone_number_id.strip()
        if not phone_number_id.isdigit() or len(phone_number_id) > 32:
            raise ValueError("El id del número debe ser solo dígitos (se ve en Meta)")
        with self._fabrica() as sesion:
            if sesion.get(NegocioDB, slug) is None:
                raise ValueError(f"No existe el negocio {slug!r}")
            ocupado = sesion.get(CanalWhatsappDB, phone_number_id)
            if ocupado is not None and ocupado.negocio_slug != slug:
                raise ValueError(f"Ese número ya está vinculado a {ocupado.negocio_slug!r}")
            # Un negocio tiene un solo número: vincular otro reemplaza el anterior.
            sesion.execute(delete(CanalWhatsappDB).where(CanalWhatsappDB.negocio_slug == slug))
            sesion.add(CanalWhatsappDB(phone_number_id=phone_number_id, negocio_slug=slug))
            sesion.commit()

    def negocio_de_whatsapp(self, phone_number_id: str) -> Negocio | None:
        with self._fabrica() as sesion:
            canal = sesion.get(CanalWhatsappDB, phone_number_id)
            fila = sesion.get(NegocioDB, canal.negocio_slug) if canal else None
            return _a_negocio(fila) if fila else None

    def numero_de_whatsapp(self, slug: str) -> str | None:
        """El id del número de WhatsApp del negocio, o None si no tiene."""
        with self._fabrica() as sesion:
            return sesion.scalar(
                select(CanalWhatsappDB.phone_number_id).where(CanalWhatsappDB.negocio_slug == slug)
            )

    def conversacion_de_contacto(
        self, slug: str, contacto: str, ventana: timedelta, ahora: datetime | None = None
    ) -> str | None:
        """La conversación de WhatsApp en curso de ese contacto, si hay una.

        Está en curso si espera a una persona (sigue siendo suya sin importar cuánto pase) o si
        hubo actividad dentro de la ventana. Pasada la ventana, el cliente empieza una nueva:
        así el historial que se manda a la IA no crece sin límite.
        """
        limite = (ahora or datetime.now(UTC)) - ventana
        with self._fabrica() as sesion:
            return sesion.scalar(
                select(ConversacionDB.id)
                .where(
                    ConversacionDB.negocio_slug == slug,
                    ConversacionDB.canal == "whatsapp",
                    ConversacionDB.contacto == contacto,
                    (ConversacionDB.estado == "derivada")
                    | (ConversacionDB.actualizada_en >= limite),
                )
                .order_by(ConversacionDB.actualizada_en.desc())
                .limit(1)
            )

    def registrar_recibido(self, mensaje_id: str, slug: str, contacto: str) -> bool:
        """Anota un mensaje entrante. False si ya estaba: Meta reintentó el mismo aviso."""
        with self._fabrica() as sesion:
            sesion.add(
                WhatsappRecibidoDB(
                    mensaje_id=mensaje_id[:128], negocio_slug=slug, contacto=contacto
                )
            )
            try:
                sesion.commit()
            except IntegrityError:
                sesion.rollback()
                return False
            return True

    def cerrar_recibido(self, mensaje_id: str, estado: str, error: str | None = None) -> None:
        with self._fabrica() as sesion:
            fila = sesion.get(WhatsappRecibidoDB, mensaje_id[:128])
            if fila is not None:
                fila.estado = estado
                fila.error = (error or "")[:300] or None
                sesion.commit()

    def recibidos_desde(self, slug: str, contacto: str, desde: datetime) -> int:
        """Cuántos mensajes mandó ese contacto desde `desde` (para frenar abusos)."""
        with self._fabrica() as sesion:
            return (
                sesion.scalar(
                    select(func.count()).where(
                        WhatsappRecibidoDB.negocio_slug == slug,
                        WhatsappRecibidoDB.contacto == contacto,
                        WhatsappRecibidoDB.creado_en >= desde,
                    )
                )
                or 0
            )
