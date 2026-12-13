from contextlib import asynccontextmanager
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.agente import responder
from app.db import SessionLocal
from app.negocio import Negocio, leer_jsons
from app.repositorio import ConflictoConversacion, Repositorio


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    # Agrega los negocios de ejemplo que falten. Requiere haber aplicado las migraciones.
    Repositorio(SessionLocal).sembrar(leer_jsons())
    yield


app = FastAPI(title="Asistente de citas", version="0.3.0", lifespan=ciclo_de_vida)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def obtener_repositorio() -> Repositorio:
    return Repositorio(SessionLocal)


RepoDep = Annotated[Repositorio, Depends(obtener_repositorio)]


class ChatIn(BaseModel):
    mensaje: str = Field(min_length=1, max_length=1000)
    sesion_id: str | None = Field(default=None, max_length=64)


class ChatOut(BaseModel):
    respuesta: str
    sesion_id: str
    derivada: bool = False  # true: la conversación espera a una persona del negocio


AVISO_DERIVADA = (
    "Tu conversación ya está con el personal del negocio. Te responderán en cuanto puedan."
)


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
    historial, ya_derivada = cargada or ([], False)
    previos = len(historial)
    historial.append({"rol": "usuario", "texto": datos.mensaje})

    motivos: list[str] = []
    if ya_derivada:
        # Con una persona a cargo el asistente calla: se guarda el mensaje y se avisa.
        texto = AVISO_DERIVADA
        historial.append({"rol": "asistente", "texto": texto, "llamadas": [], "crudo": None})
    else:
        texto = responder(historial, repo.agenda(slug), negocio, derivar=motivos.append)

    try:
        repo.guardar_turnos(
            slug, sesion_id, historial[previos:], previos, motivos[0] if motivos else None
        )
    except ConflictoConversacion:
        raise HTTPException(
            status_code=409, detail="Otra respuesta de esta conversación está en curso."
        ) from None
    return ChatOut(respuesta=texto, sesion_id=sesion_id, derivada=ya_derivada or bool(motivos))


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
