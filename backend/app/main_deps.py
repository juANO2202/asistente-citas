"""Dependencias compartidas entre las rutas públicas y las del panel."""

from typing import Annotated

from fastapi import Depends

from app.bandeja import Bandeja
from app.db import SessionLocal
from app.repositorio import Repositorio
from app.whatsapp import ClienteWhatsApp, crear_cliente


def obtener_repositorio() -> Repositorio:
    return Repositorio(SessionLocal)


RepoDep = Annotated[Repositorio, Depends(obtener_repositorio)]


def obtener_cliente_whatsapp() -> ClienteWhatsApp:
    return crear_cliente()


ClienteWhatsAppDep = Annotated[ClienteWhatsApp, Depends(obtener_cliente_whatsapp)]


def obtener_bandeja() -> Bandeja:
    # La bandeja responde por WhatsApp cuando la conversación llegó por ese canal.
    return Bandeja(SessionLocal, cliente_whatsapp=crear_cliente())


BandejaDep = Annotated[Bandeja, Depends(obtener_bandeja)]
