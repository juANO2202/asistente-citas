from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.agente import responder
from app.negocio import Agenda, Negocio, cargar_negocios

app = FastAPI(title="Asistente de citas", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Estado en memoria para las demos. Fase siguiente: PostgreSQL.
NEGOCIOS: dict[str, Negocio] = cargar_negocios()
AGENDAS: dict[str, Agenda] = {slug: Agenda() for slug in NEGOCIOS}
SESIONES: dict[tuple[str, str], list] = {}


class ChatIn(BaseModel):
    mensaje: str = Field(min_length=1, max_length=1000)
    sesion_id: str | None = Field(default=None, max_length=64)


class ChatOut(BaseModel):
    respuesta: str
    sesion_id: str


def _negocio(slug: str) -> Negocio:
    negocio = NEGOCIOS.get(slug)
    if negocio is None:
        raise HTTPException(status_code=404, detail="Negocio no encontrado")
    return negocio


@app.get("/salud")
def salud() -> dict[str, str]:
    return {"estado": "ok"}


@app.get("/negocios")
def listar_negocios() -> list[dict]:
    return [n.publico() for n in NEGOCIOS.values()]


@app.get("/negocios/{slug}")
def obtener_negocio(slug: str) -> dict:
    return _negocio(slug).publico()


@app.post("/negocios/{slug}/chat", response_model=ChatOut)
def chat(slug: str, datos: ChatIn) -> ChatOut:
    negocio = _negocio(slug)
    sesion_id = datos.sesion_id or str(uuid4())
    historial = SESIONES.setdefault((slug, sesion_id), [])
    historial.append({"rol": "usuario", "texto": datos.mensaje})
    texto = responder(historial, AGENDAS[slug], negocio)
    return ChatOut(respuesta=texto, sesion_id=sesion_id)


@app.get("/negocios/{slug}/citas")
def citas(slug: str) -> list[dict]:
    _negocio(slug)
    return [c.__dict__ for c in AGENDAS[slug].citas]
