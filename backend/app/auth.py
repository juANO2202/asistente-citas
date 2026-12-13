"""Inicio y cierre de sesión, y las dependencias que protegen las rutas del panel."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from app.config import settings
from app.cuentas import Cuentas, Usuario
from app.db import SessionLocal

COOKIE = "sesion"


def obtener_cuentas() -> Cuentas:
    return Cuentas(SessionLocal)


CuentasDep = Annotated[Cuentas, Depends(obtener_cuentas)]


def verificar_origen(request: Request) -> None:
    """Defensa extra contra CSRF: un POST desde otro sitio se rechaza aunque lleve la cookie."""
    origen = request.headers.get("origin")
    if origen is not None and origen not in settings.origenes_permitidos:
        raise HTTPException(status_code=403, detail="Origen no permitido")


def usuario_actual(request: Request, cuentas: CuentasDep) -> Usuario:
    token = request.cookies.get(COOKIE)
    usuario = cuentas.usuario_de_sesion(token) if token else None
    if usuario is None:
        raise HTTPException(status_code=401, detail="Inicia sesión para continuar")
    return usuario


def usuario_de_negocio(usuario: Annotated[Usuario, Depends(usuario_actual)]) -> Usuario:
    """Personal o administrador de un negocio. El negocio sale de la cuenta, nunca de la URL."""
    if usuario.rol not in ("personal", "admin") or usuario.negocio_slug is None:
        raise HTTPException(status_code=403, detail="No tienes permiso para esto")
    return usuario


def admin_de_negocio(usuario: Annotated[Usuario, Depends(usuario_de_negocio)]) -> Usuario:
    """Solo el administrador: precios, horarios, información y métricas no son del personal."""
    if usuario.rol != "admin":
        raise HTTPException(status_code=403, detail="Solo el administrador puede hacer esto")
    return usuario


UsuarioDep = Annotated[Usuario, Depends(usuario_actual)]
UsuarioNegocioDep = Annotated[Usuario, Depends(usuario_de_negocio)]
AdminDep = Annotated[Usuario, Depends(admin_de_negocio)]

router = APIRouter(prefix="/auth", tags=["auth"], dependencies=[Depends(verificar_origen)])


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    clave: str = Field(max_length=200)


class UsuarioOut(BaseModel):
    email: str
    nombre: str
    rol: str
    negocio_slug: str | None


def _salida(usuario: Usuario) -> UsuarioOut:
    return UsuarioOut(
        email=usuario.email,
        nombre=usuario.nombre,
        rol=usuario.rol,
        negocio_slug=usuario.negocio_slug,
    )


@router.post("/login", response_model=UsuarioOut)
def iniciar_sesion(datos: LoginIn, response: Response, cuentas: CuentasDep) -> UsuarioOut:
    usuario = cuentas.autenticar(datos.email, datos.clave)
    if usuario is None:
        raise HTTPException(
            status_code=401,
            detail="Correo o clave incorrectos, o la cuenta está bloqueada unos minutos.",
        )
    response.set_cookie(
        COOKIE,
        cuentas.iniciar_sesion(usuario),
        max_age=settings.sesion_horas * 3600,
        httponly=True,  # el JavaScript de la página nunca ve el token
        secure=settings.entorno == "produccion",
        samesite="lax",
        path="/",
    )
    return _salida(usuario)


@router.post("/logout", status_code=204)
def cerrar_sesion(request: Request, response: Response, cuentas: CuentasDep) -> None:
    token = request.cookies.get(COOKIE)
    if token:
        cuentas.cerrar_sesion(token)
    response.delete_cookie(COOKIE, path="/")


@router.get("/yo", response_model=UsuarioOut)
def quien_soy(usuario: UsuarioDep) -> UsuarioOut:
    return _salida(usuario)
