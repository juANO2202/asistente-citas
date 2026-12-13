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
