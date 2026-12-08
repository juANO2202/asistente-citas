from uuid import uuid4

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.agente import responder
from app.negocio import Agenda

app = FastAPI(title="Asistente de citas", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Estado en memoria para la demo. Fase siguiente: PostgreSQL.
AGENDA = Agenda()
SESIONES: dict[str, list] = {}


class ChatIn(BaseModel):
    mensaje: str
    sesion_id: str | None = None


class ChatOut(BaseModel):
    respuesta: str
    sesion_id: str


@app.get("/salud")
def salud() -> dict[str, str]:
    return {"estado": "ok"}


@app.post("/chat", response_model=ChatOut)
def chat(datos: ChatIn) -> ChatOut:
    sesion_id = datos.sesion_id or str(uuid4())
    historial = SESIONES.setdefault(sesion_id, [])
    historial.append({"rol": "usuario", "texto": datos.mensaje})
    texto = responder(historial, AGENDA)
    return ChatOut(respuesta=texto, sesion_id=sesion_id)


@app.get("/citas")
def citas() -> list[dict]:
    return [c.__dict__ for c in AGENDA.citas]
