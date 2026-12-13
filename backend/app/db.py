"""Conexión a la base de datos: motor, fábrica de sesiones y base de los modelos."""

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


# No abre ninguna conexión hasta la primera consulta.
engine = create_engine(settings.database_url, pool_pre_ping=True)

# Cada operación usa una sesión corta: nunca se mantiene una transacción abierta mientras
# se espera la respuesta del proveedor de IA.
SessionLocal = sessionmaker(engine, expire_on_commit=False)
