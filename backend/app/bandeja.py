"""Bandeja de conversaciones del negocio: lo que el personal lee, responde y resuelve.

Solo hay una persona atendiendo cuando la conversación está "derivada". El asistente calla
mientras tanto; al resolverla, vuelve a atender si el cliente escribe.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.modelos import ConversacionDB, MensajeDB, UsuarioDB
from app.repositorio import ConflictoConversacion, Repositorio
from app.whatsapp import ClienteWhatsApp, ErrorEnvio, enviar_mensaje, limpiar_variable

# Lo que se muestra de una conversación: los turnos con texto. Las llamadas a herramientas
# y sus resultados son internos del asistente.
VISIBLES = ("usuario", "asistente", "persona")
TEXTO_MAX = 1000
# Lo que queda anotado en la conversación cuando el personal reabre con una plantilla. El cliente
# ve el texto de la plantilla en su WhatsApp; aquí solo se deja constancia de que se mandó.
MARCA_PLANTILLA = "Mensaje de reapertura enviado"


class NoEncontrada(Exception):
    """La conversación no existe en ese negocio."""


class EstadoIncorrecto(Exception):
    """La conversación no está derivada, así que no admite esa acción."""


class VentanaCerrada(Exception):
    """Pasaron más de 24 h desde el último mensaje del cliente: WhatsApp no deja escribirle."""


class VentanaAbierta(Exception):
    """El cliente escribió hace menos de 24 h: se le puede escribir directamente, sin plantilla."""


class PlantillaYaEnviada(Exception):
    """Ya se mandó una plantilla y se espera la respuesta: repetirla sería insistirle al cliente."""


class EnvioFallido(Exception):
    """No se pudo entregar la respuesta por WhatsApp. El texto se puede mostrar al personal."""


@dataclass
class MensajeVisible:
    orden: int
    rol: str
    texto: str
    creado_en: datetime
    autor: str | None = None


@dataclass
class Resumen:
    id: str
    estado: str
    motivo: str | None
    derivada_en: datetime | None
    resuelta_en: datetime | None
    actualizada_en: datetime
    vista_previa: str
    mensajes: int
    canal: str = "web"
    contacto: str | None = None
    contacto_nombre: str | None = None


@dataclass
class Detalle:
    id: str
    estado: str
    motivo: str | None
    derivada_en: datetime | None
    resuelta_en: datetime | None
    mensajes: list[MensajeVisible]
    canal: str = "web"
    contacto: str | None = None
    contacto_nombre: str | None = None
    # Solo en WhatsApp: ¿se le puede escribir libremente? ¿se puede reabrir con la plantilla?
    ventana_abierta: bool | None = None
    plantilla_disponible: bool = False


def _visibles():
    return (MensajeDB.rol.in_(VISIBLES), MensajeDB.texto != "")


class Bandeja:
    def __init__(
        self, fabrica: sessionmaker[Session], cliente_whatsapp: ClienteWhatsApp | None = None
    ):
        self._fabrica = fabrica
        self._repo = Repositorio(fabrica)
        self._whatsapp = cliente_whatsapp

    def listar(
        self,
        slug: str,
        estado: Literal["derivada", "resuelta", "todas"] = "derivada",
        limite: int = 50,
    ) -> list[Resumen]:
        """Las que esperan a una persona primero (la más antigua arriba); luego las resueltas."""
        consulta = select(ConversacionDB).where(ConversacionDB.negocio_slug == slug)
        consulta = consulta.where(
            ConversacionDB.estado.in_(("derivada", "resuelta") if estado == "todas" else (estado,))
        )
        with self._fabrica() as sesion:
            filas = sesion.scalars(consulta).all()
            en_espera = sorted((f for f in filas if f.estado == "derivada"), key=_clave_espera)
            cerradas = sorted(
                (f for f in filas if f.estado != "derivada"),
                key=lambda f: _con_zona(f.resuelta_en or f.actualizada_en),
                reverse=True,
            )
            return [self._resumen(sesion, f) for f in (en_espera + cerradas)[:limite]]

    def _resumen(self, sesion: Session, conv: ConversacionDB) -> Resumen:
        ultimo = sesion.scalar(
            select(MensajeDB.texto)
            .where(MensajeDB.conversacion_id == conv.id, *_visibles())
            .order_by(MensajeDB.orden.desc())
            .limit(1)
        )
        total = sesion.scalar(
            select(func.count()).where(MensajeDB.conversacion_id == conv.id, *_visibles())
        )
        return Resumen(
            conv.id,
            conv.estado,
            conv.motivo_derivacion,
            conv.derivada_en,
            conv.resuelta_en,
            conv.actualizada_en,
            (ultimo or "")[:140],
            total or 0,
            conv.canal,
            conv.contacto,
            conv.contacto_nombre,
        )

    def detalle(self, slug: str, conversacion_id: str) -> Detalle | None:
        with self._fabrica() as sesion:
            conv = self._de_este_negocio(sesion, slug, conversacion_id)
            if conv is None:
                return None
            filas = sesion.execute(
                select(MensajeDB, UsuarioDB.nombre)
                .outerjoin(UsuarioDB, UsuarioDB.id == MensajeDB.autor_id)
                .where(MensajeDB.conversacion_id == conv.id, *_visibles())
                .order_by(MensajeDB.orden)
            ).all()
            mensajes = [
                MensajeVisible(m.orden, m.rol, m.texto, m.creado_en, autor) for m, autor in filas
            ]
            ventana_abierta, plantilla_disponible = None, False
            if conv.canal == "whatsapp":
                ventana_abierta = self._ventana_abierta(sesion, conv.id)
                plantilla_disponible = (
                    conv.estado == "derivada"
                    and not ventana_abierta
                    and bool(settings.whatsapp_plantilla_reabrir)
                    and not self._plantilla_reciente(sesion, conv.id)
                )
            return Detalle(
                conv.id,
                conv.estado,
                conv.motivo_derivacion,
                conv.derivada_en,
                conv.resuelta_en,
                mensajes,
                conv.canal,
                conv.contacto,
                conv.contacto_nombre,
                ventana_abierta,
                plantilla_disponible,
            )

    @staticmethod
    def _ventana() -> timedelta:
        return timedelta(hours=settings.whatsapp_ventana_horas)

    def _ventana_abierta(self, sesion: Session, conversacion_id: str) -> bool:
        """¿El cliente escribió dentro de la ventana en la que WhatsApp deja responderle?"""
        ultimo = sesion.scalar(
            select(func.max(MensajeDB.creado_en)).where(
                MensajeDB.conversacion_id == conversacion_id, MensajeDB.rol == "usuario"
            )
        )
        return ultimo is not None and datetime.now(UTC) - _con_zona(ultimo) <= self._ventana()

    def _plantilla_reciente(self, sesion: Session, conversacion_id: str) -> bool:
        desde = datetime.now(UTC) - self._ventana()
        return (
            sesion.scalar(
                select(func.count())
                .select_from(MensajeDB)
                .where(
                    MensajeDB.conversacion_id == conversacion_id,
                    MensajeDB.rol == "persona",
                    MensajeDB.texto.like(f"{MARCA_PLANTILLA}%"),
                    MensajeDB.creado_en >= desde,
                )
            )
            or 0
        ) > 0

    def responder(self, slug: str, conversacion_id: str, usuario_id: int, texto: str) -> int:
        """Agrega un mensaje de una persona del negocio. Devuelve su número de orden."""
        texto = texto.strip()
        if not texto or len(texto) > TEXTO_MAX:
            raise ValueError(f"El mensaje debe tener entre 1 y {TEXTO_MAX} caracteres")
        cargada = self._repo.cargar_conversacion(slug, conversacion_id)
        if cargada is None:
            raise NoEncontrada
        if not cargada[1]:
            raise EstadoIncorrecto
        self._enviar_por_whatsapp(slug, conversacion_id, texto)
        turno = {"rol": "persona", "texto": texto, "autor_id": usuario_id}
        for intento in range(3):
            historial, derivada = cargada
            if not derivada:
                raise EstadoIncorrecto
            try:
                self._repo.guardar_turnos(slug, conversacion_id, [turno], len(historial))
                return len(historial)
            except ConflictoConversacion:
                # El cliente escribió mientras tanto: se vuelve a leer y se reintenta.
                if intento == 2:
                    raise
                cargada = self._repo.cargar_conversacion(slug, conversacion_id)
                if cargada is None:
                    raise NoEncontrada from None
        raise AssertionError("inalcanzable")

    def _enviar_por_whatsapp(self, slug: str, conversacion_id: str, texto: str) -> None:
        """Si el cliente escribió por WhatsApp, la respuesta tiene que llegarle ahí.

        Se envía antes de guardar: si falla, no queda en la conversación un mensaje que el
        cliente nunca recibió, y el personal ve el motivo.
        """
        with self._fabrica() as sesion:
            conv = self._de_este_negocio(sesion, slug, conversacion_id)
            if conv is None or conv.canal != "whatsapp" or not conv.contacto:
                return
            contacto = conv.contacto
            if not self._ventana_abierta(sesion, conversacion_id):
                raise VentanaCerrada
        numero = self._repo.numero_de_whatsapp(slug)
        if self._whatsapp is None or numero is None:
            raise EnvioFallido("Este negocio no tiene WhatsApp configurado.")
        try:
            enviar_mensaje(self._whatsapp, numero, contacto, texto)
        except ErrorEnvio as error:
            raise EnvioFallido(str(error)) from None

    def reabrir_con_plantilla(self, slug: str, conversacion_id: str, usuario_id: int) -> None:
        """Escribe al cliente con la plantilla aprobada cuando ya no se le puede escribir libre.

        Solo si la conversación está derivada, es de WhatsApp y la ventana de 24 h está cerrada.
        Una sola vez por ventana: si el cliente no responde, insistirle solo molesta (y cuesta).
        Se envía antes de anotarlo, como las respuestas: si Meta la rechaza no queda constancia.
        """
        if not settings.whatsapp_plantilla_reabrir:
            raise EnvioFallido("No hay una plantilla de reapertura configurada.")
        with self._fabrica() as sesion:
            conv = self._de_este_negocio(sesion, slug, conversacion_id)
            if conv is None:
                raise NoEncontrada
            if conv.estado != "derivada" or conv.canal != "whatsapp" or not conv.contacto:
                raise EstadoIncorrecto
            if self._ventana_abierta(sesion, conversacion_id):
                raise VentanaAbierta
            if self._plantilla_reciente(sesion, conversacion_id):
                raise PlantillaYaEnviada
            contacto, nombre_cliente = conv.contacto, conv.contacto_nombre or ""
        numero = self._repo.numero_de_whatsapp(slug)
        negocio = self._repo.obtener_negocio(slug)
        if self._whatsapp is None or numero is None or negocio is None:
            raise EnvioFallido("Este negocio no tiene WhatsApp configurado.")
        variables = [limpiar_variable(nombre_cliente), limpiar_variable(negocio.nombre)]
        try:
            self._whatsapp.enviar_plantilla(
                numero,
                contacto,
                settings.whatsapp_plantilla_reabrir,
                settings.whatsapp_plantilla_idioma,
                variables,
            )
        except ErrorEnvio as error:
            raise EnvioFallido(str(error)) from None
        nota = (
            f"{MARCA_PLANTILLA} (plantilla «{settings.whatsapp_plantilla_reabrir}»). "
            "Cuando el cliente responda, podrás escribirle aquí."
        )
        turno = {"rol": "persona", "texto": nota, "autor_id": usuario_id}
        for intento in range(3):
            cargada = self._repo.cargar_conversacion(slug, conversacion_id)
            if cargada is None:
                raise NoEncontrada
            try:
                self._repo.guardar_turnos(slug, conversacion_id, [turno], len(cargada[0]))
                return
            except ConflictoConversacion:
                if intento == 2:
                    raise

    def resolver(self, slug: str, conversacion_id: str, usuario_id: int) -> None:
        with self._fabrica() as sesion:
            conv = self._de_este_negocio(sesion, slug, conversacion_id, bloquear=True)
            if conv is None:
                raise NoEncontrada
            if conv.estado != "derivada":
                raise EstadoIncorrecto
            conv.estado = "resuelta"
            conv.resuelta_en = func.now()
            conv.resuelta_por_id = usuario_id
            sesion.commit()

    def novedades_para_el_cliente(
        self, slug: str, conversacion_id: str, desde: int
    ) -> tuple[list[MensajeVisible], str, int] | None:
        """Respuestas del personal posteriores al turno `desde`, el estado y el último turno visto.

        El cliente guarda el último turno que recibió y lo manda de vuelta: así cada respuesta
        le llega una sola vez aunque consulte seguido.
        """
        with self._fabrica() as sesion:
            conv = self._de_este_negocio(sesion, slug, conversacion_id)
            if conv is None:
                return None
            filas = sesion.scalars(
                select(MensajeDB)
                .where(
                    MensajeDB.conversacion_id == conv.id,
                    MensajeDB.rol == "persona",
                    MensajeDB.orden > desde,
                )
                .order_by(MensajeDB.orden)
            ).all()
            nuevos = [MensajeVisible(m.orden, m.rol, m.texto, m.creado_en) for m in filas]
            return nuevos, conv.estado, nuevos[-1].orden if nuevos else desde

    @staticmethod
    def _de_este_negocio(
        sesion: Session, slug: str, conversacion_id: str, bloquear: bool = False
    ) -> ConversacionDB | None:
        consulta = select(ConversacionDB).where(
            ConversacionDB.id == conversacion_id, ConversacionDB.negocio_slug == slug
        )
        return sesion.scalar(consulta.with_for_update() if bloquear else consulta)


def _con_zona(momento: datetime) -> datetime:
    return momento if momento.tzinfo else momento.replace(tzinfo=UTC)


def _clave_espera(conv: ConversacionDB) -> datetime:
    return _con_zona(conv.derivada_en or conv.actualizada_en)


__all__ = [
    "Bandeja",
    "ConflictoConversacion",
    "EnvioFallido",
    "EstadoIncorrecto",
    "NoEncontrada",
    "PlantillaYaEnviada",
    "VentanaAbierta",
    "VentanaCerrada",
]
