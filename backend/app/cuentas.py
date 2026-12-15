"""Usuarios del panel, sesiones y auditoría.

Nunca se guarda una clave ni un token en claro: solo el hash argon2 de la clave y el sha256
del token de sesión.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.modelos import ROLES, AuditoriaDB, NegocioDB, SesionDB, UsuarioDB
from app.seguridad import (
    hash_token,
    hashear_clave,
    necesita_rehash,
    nuevo_token,
    verificar_clave,
)

CLAVE_MIN = 10
CLAVE_MAX = 200
EQUIPO_MAX = 25  # personas del personal por negocio: tope para que nadie llene la tabla


@dataclass(frozen=True)
class Usuario:
    id: int
    email: str
    nombre: str
    rol: str
    negocio_slug: str | None


def _ahora() -> datetime:
    return datetime.now(UTC)


def _con_zona(momento: datetime) -> datetime:
    """SQLite devuelve fechas sin zona horaria; todo lo guardado está en UTC."""
    return momento if momento.tzinfo else momento.replace(tzinfo=UTC)


def _a_usuario(fila: UsuarioDB) -> Usuario:
    return Usuario(fila.id, fila.email, fila.nombre, fila.rol, fila.negocio_slug)


@dataclass(frozen=True)
class Miembro:
    """Una persona del equipo de un negocio, tal como la ve su administrador."""

    id: int
    email: str
    nombre: str
    rol: str
    activo: bool
    ultimo_acceso: datetime | None
    bloqueado: bool


def _a_miembro(fila: UsuarioDB, ahora: datetime) -> Miembro:
    bloqueado = bool(fila.bloqueado_hasta and _con_zona(fila.bloqueado_hasta) > ahora)
    return Miembro(
        fila.id, fila.email, fila.nombre, fila.rol, fila.activo, fila.ultimo_acceso, bloqueado
    )


class Cuentas:
    def __init__(self, fabrica: sessionmaker[Session], ahora: Callable[[], datetime] = _ahora):
        self._fabrica = fabrica
        self._ahora = ahora

    def crear_usuario(
        self, email: str, nombre: str, rol: str, clave: str, negocio_slug: str | None = None
    ) -> Usuario:
        email = email.strip().lower()
        if "@" not in email or len(email) > 254:
            raise ValueError("Correo inválido")
        if rol not in ROLES:
            raise ValueError(f"Rol desconocido: {rol!r}")
        if (rol == "superadmin") != (negocio_slug is None):
            raise ValueError("El superadmin no tiene negocio; los demás roles sí")
        if len(clave) < CLAVE_MIN:
            raise ValueError(f"La clave debe tener al menos {CLAVE_MIN} caracteres")
        with self._fabrica() as sesion:
            if negocio_slug is not None and sesion.get(NegocioDB, negocio_slug) is None:
                raise ValueError(f"No existe el negocio {negocio_slug!r}")
            fila = UsuarioDB(
                email=email,
                nombre=nombre.strip(),
                rol=rol,
                negocio_slug=negocio_slug,
                clave_hash=hashear_clave(clave),
            )
            sesion.add(fila)
            try:
                sesion.commit()
            except IntegrityError:
                sesion.rollback()
                raise ValueError("Ya existe una cuenta con ese correo") from None
            return _a_usuario(fila)

    # ---------- equipo: lo que el administrador del negocio puede hacer ----------
    # Solo se gestiona al *personal* del propio negocio. Los administradores y el superadmin no
    # se tocan desde aquí: así un administrador no puede dejar fuera a otro ni a sí mismo.

    def listar_equipo(self, negocio_slug: str) -> list[Miembro]:
        ahora = self._ahora()
        with self._fabrica() as sesion:
            filas = sesion.scalars(
                select(UsuarioDB)
                .where(UsuarioDB.negocio_slug == negocio_slug)
                .order_by(UsuarioDB.rol, UsuarioDB.nombre, UsuarioDB.id)
            )
            return [_a_miembro(fila, ahora) for fila in filas]

    def crear_personal(self, negocio_slug: str, email: str, nombre: str, clave: str) -> Miembro:
        nombre = nombre.strip()
        if not nombre or len(nombre) > 120:
            raise ValueError("El nombre es obligatorio y admite hasta 120 caracteres")
        if len(clave) > CLAVE_MAX:
            raise ValueError("La clave es demasiado larga")
        with self._fabrica() as sesion:
            total = sesion.scalar(
                select(func.count())
                .select_from(UsuarioDB)
                .where(UsuarioDB.negocio_slug == negocio_slug, UsuarioDB.rol == "personal")
            )
        if (total or 0) >= EQUIPO_MAX:
            raise ValueError(f"Un negocio admite hasta {EQUIPO_MAX} personas en el personal")
        creado = self.crear_usuario(email, nombre, "personal", clave, negocio_slug)
        with self._fabrica() as sesion:
            return _a_miembro(sesion.get(UsuarioDB, creado.id), self._ahora())

    def _personal_de(self, sesion: Session, negocio_slug: str, usuario_id: int) -> UsuarioDB | None:
        fila = sesion.get(UsuarioDB, usuario_id)
        if fila is None or fila.negocio_slug != negocio_slug or fila.rol != "personal":
            return None
        return fila

    def cambiar_activo(self, negocio_slug: str, usuario_id: int, activo: bool) -> Miembro | None:
        """Da de baja o de alta a una persona del personal. Dar de baja cierra sus sesiones."""
        with self._fabrica() as sesion:
            fila = self._personal_de(sesion, negocio_slug, usuario_id)
            if fila is None:
                return None
            fila.activo = activo
            if not activo:
                sesion.execute(delete(SesionDB).where(SesionDB.usuario_id == fila.id))
            sesion.commit()
            return _a_miembro(fila, self._ahora())

    def restablecer_clave(self, negocio_slug: str, usuario_id: int, clave: str) -> bool:
        """Fija una clave nueva para alguien del personal, levanta su bloqueo y cierra sus sesiones."""
        if not CLAVE_MIN <= len(clave) <= CLAVE_MAX:
            raise ValueError(f"La clave debe tener entre {CLAVE_MIN} y {CLAVE_MAX} caracteres")
        with self._fabrica() as sesion:
            fila = self._personal_de(sesion, negocio_slug, usuario_id)
            if fila is None:
                return False
            fila.clave_hash = hashear_clave(clave)
            fila.intentos_fallidos = 0
            fila.bloqueado_hasta = None
            sesion.execute(delete(SesionDB).where(SesionDB.usuario_id == fila.id))
            sesion.commit()
            return True

    def cambiar_clave(
        self, usuario: Usuario, actual: str, nueva: str, conservar_token: str | None = None
    ) -> bool:
        """Cambia la clave propia. False si la actual no es correcta (cuenta para el bloqueo).

        Cierra las demás sesiones de la persona y conserva la que hace el cambio.
        """
        if not CLAVE_MIN <= len(nueva) <= CLAVE_MAX:
            raise ValueError(f"La clave debe tener entre {CLAVE_MIN} y {CLAVE_MAX} caracteres")
        if nueva == actual:
            raise ValueError("La clave nueva tiene que ser distinta de la actual")
        if self.autenticar(usuario.email, actual) is None:
            return False
        with self._fabrica() as sesion:
            fila = sesion.get(UsuarioDB, usuario.id)
            fila.clave_hash = hashear_clave(nueva)
            otras = delete(SesionDB).where(SesionDB.usuario_id == fila.id)
            if conservar_token:
                otras = otras.where(SesionDB.token_hash != hash_token(conservar_token))
            sesion.execute(otras)
            sesion.commit()
        return True

    def autenticar(self, email: str, clave: str) -> Usuario | None:
        """Devuelve el usuario si la clave es correcta; None en cualquier otro caso.

        Tras `max_intentos_login` fallos la cuenta se bloquea `bloqueo_login_minutos`. El
        resultado no distingue "no existe", "clave mala" y "bloqueada".
        """
        email = email.strip().lower()
        ahora = self._ahora()
        with self._fabrica() as sesion:
            fila = sesion.scalar(
                select(UsuarioDB).where(UsuarioDB.email == email).with_for_update()
            )
            if fila is None or not fila.activo:
                verificar_clave(None, clave)  # gasta el mismo tiempo que un intento real
                return None
            if fila.bloqueado_hasta and _con_zona(fila.bloqueado_hasta) > ahora:
                return None
            if not verificar_clave(fila.clave_hash, clave):
                fila.intentos_fallidos += 1
                if fila.intentos_fallidos >= settings.max_intentos_login:
                    fila.bloqueado_hasta = ahora + timedelta(minutes=settings.bloqueo_login_minutos)
                    fila.intentos_fallidos = 0
                sesion.commit()
                return None
            fila.intentos_fallidos = 0
            fila.bloqueado_hasta = None
            fila.ultimo_acceso = ahora
            if necesita_rehash(fila.clave_hash):
                fila.clave_hash = hashear_clave(clave)
            sesion.commit()
            return _a_usuario(fila)

    def iniciar_sesion(self, usuario: Usuario) -> str:
        """Crea una sesión nueva y devuelve su token (solo se entrega una vez)."""
        token = nuevo_token()
        with self._fabrica() as sesion:
            sesion.add(
                SesionDB(
                    token_hash=hash_token(token),
                    usuario_id=usuario.id,
                    expira_en=self._ahora() + timedelta(hours=settings.sesion_horas),
                )
            )
            sesion.execute(delete(SesionDB).where(SesionDB.expira_en < self._ahora()))
            sesion.commit()
        return token

    def usuario_de_sesion(self, token: str) -> Usuario | None:
        with self._fabrica() as sesion:
            fila = sesion.get(SesionDB, hash_token(token))
            if fila is None or _con_zona(fila.expira_en) <= self._ahora():
                return None
            usuario = sesion.get(UsuarioDB, fila.usuario_id)
            return _a_usuario(usuario) if usuario and usuario.activo else None

    def cerrar_sesion(self, token: str) -> None:
        with self._fabrica() as sesion:
            sesion.execute(delete(SesionDB).where(SesionDB.token_hash == hash_token(token)))
            sesion.commit()

    def registrar(
        self,
        usuario: Usuario,
        accion: str,
        objeto: str,
        detalle: dict | None = None,
        una_vez_en: timedelta | None = None,
    ) -> None:
        """Anota una acción. Con `una_vez_en`, no repite la misma acción de la misma persona
        sobre el mismo objeto dentro de esa ventana (p. ej. una pantalla que se refresca sola)."""
        with self._fabrica() as sesion:
            if una_vez_en is not None:
                ultima = sesion.scalar(
                    select(func.max(AuditoriaDB.creada_en)).where(
                        AuditoriaDB.usuario_id == usuario.id,
                        AuditoriaDB.accion == accion,
                        AuditoriaDB.objeto == objeto,
                    )
                )
                if ultima is not None and datetime.now(UTC) - _con_zona(ultima) < una_vez_en:
                    return
            sesion.add(
                AuditoriaDB(
                    negocio_slug=usuario.negocio_slug,
                    usuario_id=usuario.id,
                    accion=accion,
                    objeto=objeto,
                    detalle=detalle,
                )
            )
            sesion.commit()

    def sembrar_demo(self, ruta: Path) -> list[str]:
        """Crea las cuentas de demostración de `ruta` que aún no existan (solo desarrollo)."""
        if settings.entorno != "desarrollo" or not ruta.is_file():
            return []
        creadas: list[str] = []
        for datos in json.loads(ruta.read_text(encoding="utf-8")):
            try:
                self.crear_usuario(
                    datos["email"],
                    datos["nombre"],
                    datos["rol"],
                    datos["clave"],
                    datos.get("negocio"),
                )
            except ValueError:
                continue  # ya existe, o el negocio no está sembrado
            creadas.append(datos["email"])
        return creadas
