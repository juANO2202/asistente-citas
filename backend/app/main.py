from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app import auth, canal_whatsapp, panel
from app.atencion import atender
from app.config import ORIGEN_RED_LOCAL, origenes_en_red_local, settings
from app.cuentas import Cuentas
from app.db import SessionLocal
from app.main_deps import BandejaDep, RepoDep, obtener_bandeja, obtener_repositorio  # noqa: F401
from app.negocio import Negocio, leer_jsons
from app.repositorio import ConflictoConversacion, Repositorio


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    # Agrega los negocios de ejemplo que falten. Requiere haber aplicado las migraciones.
    Repositorio(SessionLocal).sembrar(leer_jsons())
    # Cuentas de demostración: solo si ENTORNO=desarrollo y existe el archivo local.
    Cuentas(SessionLocal).sembrar_demo(
        Path(__file__).resolve().parent.parent / "data" / "usuarios-demo.json"
    )
    yield


app = FastAPI(title="Asistente de citas", version="0.3.0", lifespan=ciclo_de_vida)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origenes_permitidos,
    allow_origin_regex=ORIGEN_RED_LOCAL if origenes_en_red_local() else None,
    allow_credentials=True,  # el panel usa la cookie de sesión
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth.router)
app.include_router(panel.router)
app.include_router(canal_whatsapp.router)


class ChatIn(BaseModel):
    mensaje: str = Field(min_length=1, max_length=1000)
    sesion_id: str | None = Field(default=None, max_length=64)


class ChatOut(BaseModel):
    respuesta: str  # vacía cuando una persona ya está atendiendo y no hace falta avisar nada
    sesion_id: str
    derivada: bool = False  # true: la conversación espera a una persona del negocio


class MensajePersonal(BaseModel):
    orden: int
    texto: str
    creado_en: datetime


class NovedadesOut(BaseModel):
    mensajes: list[MensajePersonal]
    estado: Literal["ia", "derivada", "resuelta"]
    hasta: int  # el cliente lo manda de vuelta como `desde` en la siguiente consulta


def _negocio(repo: Repositorio, slug: str) -> Negocio:
    negocio = repo.obtener_negocio(slug)
    if negocio is None:
        raise HTTPException(status_code=404, detail="Negocio no encontrado")
    return negocio


@app.get("/salud")
def salud() -> dict[str, str]:
    return {"estado": "ok"}


@app.get("/negocios")
def listar_negocios(repo: RepoDep) -> list[dict]:
    return [n.publico() for n in repo.listar_negocios()]


@app.get("/negocios/{slug}")
def obtener_negocio(slug: str, repo: RepoDep) -> dict:
    return _negocio(repo, slug).publico()


@app.post("/negocios/{slug}/chat", response_model=ChatOut)
def chat(slug: str, datos: ChatIn, repo: RepoDep) -> ChatOut:
    negocio = _negocio(repo, slug)
    # Los identificadores los genera el servidor: un sesion_id desconocido (o de otro
    # negocio) empieza una conversación nueva en vez de adoptar el id que mandó el cliente.
    cargada = repo.cargar_conversacion(slug, datos.sesion_id) if datos.sesion_id else None
    sesion_id = datos.sesion_id if cargada is not None else str(uuid4())
    try:
        texto, derivada = atender(repo, negocio, sesion_id, cargada, datos.mensaje)
    except ConflictoConversacion:
        raise HTTPException(
            status_code=409, detail="Otra respuesta de esta conversación está en curso."
        ) from None
    return ChatOut(respuesta=texto, sesion_id=sesion_id, derivada=derivada)


@app.get("/negocios/{slug}/chat/{sesion_id}/novedades", response_model=NovedadesOut)
def novedades(
    slug: str, sesion_id: str, bandeja: BandejaDep, repo: RepoDep, desde: int = -1
) -> NovedadesOut:
    """Respuestas del personal para el cliente. El `sesion_id` (aleatorio) hace de llave."""
    _negocio(repo, slug)
    encontrado = bandeja.novedades_para_el_cliente(slug, sesion_id, desde)
    if encontrado is None:
        raise HTTPException(status_code=404, detail="Conversación no encontrada")
    nuevos, estado, hasta = encontrado
    return NovedadesOut(
        mensajes=[
            MensajePersonal(orden=m.orden, texto=m.texto, creado_en=m.creado_en) for m in nuevos
        ],
        estado=estado,
        hasta=hasta,
    )


@app.get("/negocios/{slug}/citas")
def citas(slug: str, repo: RepoDep) -> list[dict]:
    """Agenda pública de la demo. Sin teléfono: este endpoint no tiene autenticación."""
    _negocio(repo, slug)
    return [
        {
            "nombre": c.nombre,
            "fecha": c.fecha,
            "hora": c.hora,
            "motivo": c.motivo,
            "estado": c.estado,
        }
        for c in repo.agenda(slug).listar()
    ]
