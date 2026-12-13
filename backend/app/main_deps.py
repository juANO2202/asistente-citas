"""Dependencias compartidas entre las rutas públicas y las del panel."""

from typing import Annotated

from fastapi import Depends

from app.db import SessionLocal
from app.repositorio import Repositorio


def obtener_repositorio() -> Repositorio:
    return Repositorio(SessionLocal)


RepoDep = Annotated[Repositorio, Depends(obtener_repositorio)]
