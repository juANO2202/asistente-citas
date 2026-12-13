"""Tablas de la base de datos."""

from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

# JSONB en PostgreSQL; JSON genérico en otros motores (las pruebas usan SQLite).
JSON_FLEXIBLE = JSON().with_variant(JSONB(), "postgresql")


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
