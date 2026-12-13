"""Tablas de la base de datos."""

from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

# JSONB en PostgreSQL; JSON genérico en otros motores (las pruebas usan SQLite).
# none_as_null: un valor None se guarda como NULL de SQL y no como el JSON `null`.
JSON_FLEXIBLE = JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql")


class NegocioDB(Base):
    __tablename__ = "negocios"

    slug: Mapped[str] = mapped_column(String(64), primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120))
    rubro: Mapped[str] = mapped_column(String(60))
    descripcion_asistente: Mapped[str] = mapped_column(Text)
    saludo: Mapped[str] = mapped_column(Text)
    sugerencias: Mapped[list[str]] = mapped_column(JSON_FLEXIBLE)
    info: Mapped[str] = mapped_column(Text)
    duracion_min: Mapped[int]
    # {"0": [["09:00", "13:00"], ...], ...}: día de la semana (0 = lunes) -> tramos
    horario: Mapped[dict[str, list[list[str]]]] = mapped_column(JSON_FLEXIBLE)
    reglas_extra: Mapped[str] = mapped_column(Text, default="")


class CitaDB(Base):
    __tablename__ = "citas"
    # Una sola cita por negocio, día y hora. La base lo garantiza aunque dos clientes
    # intenten reservar la misma hora al mismo tiempo.
    __table_args__ = (UniqueConstraint("negocio_slug", "fecha", "hora", name="uq_cita_horario"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    negocio_slug: Mapped[str] = mapped_column(
        String(64), ForeignKey("negocios.slug", ondelete="CASCADE")
    )
    nombre: Mapped[str] = mapped_column(String(120))
    telefono: Mapped[str] = mapped_column(String(30))
    fecha: Mapped[date] = mapped_column(Date)
    hora: Mapped[str] = mapped_column(String(5))  # HH:MM
    motivo: Mapped[str] = mapped_column(String(300))
    creada_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ConversacionDB(Base):
    """Un chat entre un cliente y el asistente de un negocio."""

    __tablename__ = "conversaciones"
    # Para la bandeja del negocio: sus conversaciones, las más recientes primero.
    __table_args__ = (
        Index("ix_conversaciones_negocio_actividad", "negocio_slug", "actualizada_en"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # es el sesion_id del chat
    negocio_slug: Mapped[str] = mapped_column(
        String(64), ForeignKey("negocios.slug", ondelete="CASCADE")
    )
    creada_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actualizada_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class MensajeDB(Base):
    """Un turno del historial neutral (ver app/proveedores/base.py), en orden."""

    __tablename__ = "mensajes"
    __table_args__ = (UniqueConstraint("conversacion_id", "orden", name="uq_mensaje_orden"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    conversacion_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("conversaciones.id", ondelete="CASCADE")
    )
    orden: Mapped[int]
    rol: Mapped[str] = mapped_column(String(12))  # usuario | asistente | herramienta
    texto: Mapped[str] = mapped_column(Text, default="")
    llamadas: Mapped[list | None] = mapped_column(JSON_FLEXIBLE, default=None)  # del asistente
    resultados: Mapped[list | None] = mapped_column(JSON_FLEXIBLE, default=None)  # de herramienta
    # Turno original del proveedor, solo si hace falta reenviarlo tal cual (firmas de Gemini).
    crudo: Mapped[dict | None] = mapped_column(JSON_FLEXIBLE, default=None)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
