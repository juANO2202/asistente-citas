"""Rutas del panel del negocio. Todas exigen sesión y filtran por el negocio de la cuenta."""

from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from app.auth import CuentasDep, UsuarioNegocioDep, verificar_origen
from app.bandeja import TEXTO_MAX, EstadoIncorrecto, NoEncontrada
from app.main_deps import BandejaDep, RepoDep
from app.repositorio import ConflictoConversacion

router = APIRouter(prefix="/panel", tags=["panel"], dependencies=[Depends(verificar_origen)])


class CitaPanel(BaseModel):
    id: int
    nombre: str
    telefono: str
    fecha: str
    hora: str
    motivo: str
    estado: str


class CambioEstado(BaseModel):
    estado: Literal["por_confirmar", "confirmada", "cancelada"]


@router.get("/citas", response_model=list[CitaPanel])
def listar_citas(
    usuario: UsuarioNegocioDep, repo: RepoDep, incluir_canceladas: bool = False
) -> list[CitaPanel]:
    citas = repo.agenda(usuario.negocio_slug).listar(incluir_canceladas)
    return [CitaPanel(**vars(c)) for c in citas]


@router.post("/citas/{cita_id}/estado", response_model=CitaPanel)
def cambiar_estado(
    cita_id: int,
    datos: CambioEstado,
    usuario: UsuarioNegocioDep,
    repo: RepoDep,
    cuentas: CuentasDep,
) -> CitaPanel:
    agenda = repo.agenda(usuario.negocio_slug)
    actual = next((c for c in agenda.listar(incluir_canceladas=True) if c.id == cita_id), None)
    if actual is None:
        raise HTTPException(status_code=404, detail="Cita no encontrada")
    if actual.estado != datos.estado:
        if not agenda.cambiar_estado(cita_id, datos.estado):
            raise HTTPException(status_code=409, detail="Esa hora ya la tomó otro cliente")
        cuentas.registrar(
            usuario,
            f"cita.{datos.estado}",
            f"cita:{cita_id}",
            {"desde": actual.estado, "hasta": datos.estado},
        )
    actual.estado = datos.estado
    return CitaPanel(**vars(actual))


# ---- Bandeja de conversaciones derivadas ----


class ConversacionResumen(BaseModel):
    id: str
    estado: Literal["derivada", "resuelta"]
    motivo: str | None
    derivada_en: datetime | None
    resuelta_en: datetime | None
    actualizada_en: datetime
    vista_previa: str
    mensajes: int


class MensajeOut(BaseModel):
    orden: int
    rol: Literal["usuario", "asistente", "persona"]
    texto: str
    creado_en: datetime
    autor: str | None = None


class ConversacionDetalle(BaseModel):
    id: str
    estado: Literal["ia", "derivada", "resuelta"]
    motivo: str | None
    derivada_en: datetime | None
    resuelta_en: datetime | None
    mensajes: list[MensajeOut]


class MensajeIn(BaseModel):
    texto: str = Field(min_length=1, max_length=TEXTO_MAX)


@router.get("/conversaciones", response_model=list[ConversacionResumen])
def listar_conversaciones(
    usuario: UsuarioNegocioDep,
    bandeja: BandejaDep,
    estado: Literal["derivada", "resuelta", "todas"] = "derivada",
) -> list[ConversacionResumen]:
    return [ConversacionResumen(**vars(r)) for r in bandeja.listar(usuario.negocio_slug, estado)]


@router.get("/conversaciones/{conversacion_id}", response_model=ConversacionDetalle)
def ver_conversacion(
    conversacion_id: str, usuario: UsuarioNegocioDep, bandeja: BandejaDep, cuentas: CuentasDep
) -> ConversacionDetalle:
    detalle = bandeja.detalle(usuario.negocio_slug, conversacion_id)
    if detalle is None:
        raise HTTPException(status_code=404, detail="Conversación no encontrada")
    # Leer lo que escribió un cliente es un acceso a datos personales: queda registrado.
    cuentas.registrar(
        usuario,
        "conversacion.leer",
        f"conversacion:{conversacion_id}",
        una_vez_en=timedelta(minutes=30),
    )
    return ConversacionDetalle(
        id=detalle.id,
        estado=detalle.estado,
        motivo=detalle.motivo,
        derivada_en=detalle.derivada_en,
        resuelta_en=detalle.resuelta_en,
        mensajes=[MensajeOut(**vars(m)) for m in detalle.mensajes],
    )


@router.post("/conversaciones/{conversacion_id}/mensajes", status_code=201)
def responder_conversacion(
    conversacion_id: str,
    datos: MensajeIn,
    usuario: UsuarioNegocioDep,
    bandeja: BandejaDep,
    cuentas: CuentasDep,
) -> dict[str, int]:
    try:
        orden = bandeja.responder(usuario.negocio_slug, conversacion_id, usuario.id, datos.texto)
    except NoEncontrada:
        raise HTTPException(status_code=404, detail="Conversación no encontrada") from None
    except EstadoIncorrecto:
        raise HTTPException(
            status_code=409, detail="Esta conversación ya no está esperando a una persona"
        ) from None
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    except ConflictoConversacion:
        raise HTTPException(
            status_code=409, detail="La conversación cambió mientras escribías. Inténtalo de nuevo."
        ) from None
    cuentas.registrar(usuario, "conversacion.responder", f"conversacion:{conversacion_id}", None)
    return {"orden": orden}


@router.post("/conversaciones/{conversacion_id}/resolver", status_code=204)
def resolver_conversacion(
    conversacion_id: str, usuario: UsuarioNegocioDep, bandeja: BandejaDep, cuentas: CuentasDep
) -> Response:
    try:
        bandeja.resolver(usuario.negocio_slug, conversacion_id, usuario.id)
    except NoEncontrada:
        raise HTTPException(status_code=404, detail="Conversación no encontrada") from None
    except EstadoIncorrecto:
        raise HTTPException(
            status_code=409, detail="Esta conversación ya no está esperando a una persona"
        ) from None
    cuentas.registrar(usuario, "conversacion.resolver", f"conversacion:{conversacion_id}", None)
    return Response(status_code=204)
