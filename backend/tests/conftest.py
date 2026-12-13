"""Base de datos de pruebas.

Por defecto usa SQLite en memoria (rápido, sin servidor). Para probar contra PostgreSQL:

    $env:TEST_DATABASE_URL = "postgresql+psycopg://citas:citas@localhost:5432/citas_test"

Las tablas se crean y se borran en cada prueba: usa una base distinta a la de desarrollo.
"""

import os
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import modelos  # noqa: F401  (registra las tablas)
from app.auth import obtener_cuentas
from app.bandeja import Bandeja
from app.config import settings
from app.cuentas import Cuentas
from app.db import Base
from app.main import app, obtener_bandeja, obtener_repositorio
from app.negocio import leer_jsons
from app.repositorio import Repositorio


@pytest.fixture
def repo():
    url = os.environ.get("TEST_DATABASE_URL", "sqlite://")
    if url.startswith("sqlite"):
        motor = create_engine(url, poolclass=StaticPool, connect_args={"check_same_thread": False})
    else:
        motor = create_engine(url)
    Base.metadata.drop_all(motor)
    Base.metadata.create_all(motor)
    repositorio = Repositorio(sessionmaker(motor, expire_on_commit=False))
    repositorio.sembrar(leer_jsons())
    yield repositorio
    Base.metadata.drop_all(motor)
    motor.dispose()


class Reloj:
    """Hora controlable para probar bloqueos y vencimientos."""

    def __init__(self):
        self.ahora = datetime(2026, 12, 14, 9, 0, tzinfo=UTC)

    def __call__(self):
        return self.ahora


@pytest.fixture
def reloj():
    return Reloj()


@pytest.fixture
def cuentas(repo, reloj):
    return Cuentas(repo._fabrica, ahora=reloj)


@pytest.fixture(autouse=True)
def entorno_de_desarrollo(monkeypatch):
    # El cliente de pruebas usa http: la cookie "secure" no se reenviaría.
    monkeypatch.setattr(settings, "entorno", "desarrollo")


@pytest.fixture
def bandeja(repo):
    return Bandeja(repo._fabrica)


@pytest.fixture
def cliente(repo, cuentas, bandeja):
    app.dependency_overrides[obtener_repositorio] = lambda: repo
    app.dependency_overrides[obtener_bandeja] = lambda: bandeja
    app.dependency_overrides[obtener_cuentas] = lambda: cuentas
    yield TestClient(app)
    app.dependency_overrides.clear()
