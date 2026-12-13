"""Rutas del panel del negocio. Todas exigen sesión y filtran por el negocio de la cuenta."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import CuentasDep, UsuarioNegocioDep, verificar_origen
from app.main_deps import RepoDep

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
