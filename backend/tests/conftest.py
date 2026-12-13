"""Base de datos de pruebas.

Por defecto usa SQLite en memoria (rápido, sin servidor). Para probar contra PostgreSQL:

    $env:TEST_DATABASE_URL = "postgresql+psycopg://citas:citas@localhost:5432/citas_test"

Las tablas se crean y se borran en cada prueba: usa una base distinta a la de desarrollo.
"""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import modelos  # noqa: F401  (registra las tablas)
from app.db import Base
from app.main import app, obtener_repositorio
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


@pytest.fixture
def cliente(repo):
    app.dependency_overrides[obtener_repositorio] = lambda: repo
    yield TestClient(app)
    app.dependency_overrides.clear()
