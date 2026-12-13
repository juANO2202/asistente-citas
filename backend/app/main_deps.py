"""Dependencias compartidas entre las rutas públicas y las del panel."""

from typing import Annotated

from fastapi import Depends

from app.bandeja import Bandeja
from app.db import SessionLocal
from app.repositorio import Repositorio


def obtener_repositorio() -> Repositorio:
    return Repositorio(SessionLocal)


RepoDep = Annotated[Repositorio, Depends(obtener_repositorio)]


def obtener_bandeja() -> Bandeja:
    return Bandeja(SessionLocal)


BandejaDep = Annotated[Bandeja, Depends(obtener_bandeja)]
