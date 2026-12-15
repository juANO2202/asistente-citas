"""Rutas del panel del negocio. Todas exigen sesión y filtran por el negocio de la cuenta."""

from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from app.auth import AdminDep, CuentasDep, UsuarioNegocioDep, verificar_origen
from app.bandeja import (
    TEXTO_MAX,
    EnvioFallido,
    EstadoIncorrecto,
    NoEncontrada,
    PlantillaYaEnviada,
    VentanaAbierta,
    VentanaCerrada,
)
from app.cuentas import CLAVE_MAX, CLAVE_MIN, Miembro
from app.edicion import NegocioEdicion, diferencias, vista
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
    canal: Literal["web", "whatsapp"] = "web"
    contacto: str | None = None
    contacto_nombre: str | None = None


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
    canal: Literal["web", "whatsapp"] = "web"
    contacto: str | None = None
    contacto_nombre: str | None = None
    ventana_abierta: bool | None = None
    plantilla_disponible: bool = False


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
        canal=detalle.canal,
        contacto=detalle.contacto,
        contacto_nombre=detalle.contacto_nombre,
        ventana_abierta=detalle.ventana_abierta,
        plantilla_disponible=detalle.plantilla_disponible,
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
    except VentanaCerrada:
        raise HTTPException(
            status_code=409,
            detail=(
                "Pasaron más de 24 horas desde el último mensaje del cliente: WhatsApp solo deja "
                "responder dentro de ese plazo. Espera a que vuelva a escribir."
            ),
        ) from None
    except EnvioFallido as error:
        raise HTTPException(status_code=502, detail=str(error)) from None
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    except ConflictoConversacion:
        raise HTTPException(
            status_code=409, detail="La conversación cambió mientras escribías. Inténtalo de nuevo."
        ) from None
    cuentas.registrar(usuario, "conversacion.responder", f"conversacion:{conversacion_id}", None)
    return {"orden": orden}


@router.post("/conversaciones/{conversacion_id}/plantilla", status_code=201)
def reabrir_con_plantilla(
    conversacion_id: str, usuario: UsuarioNegocioDep, bandeja: BandejaDep, cuentas: CuentasDep
) -> dict[str, str]:
    """Escribe al cliente de WhatsApp con la plantilla aprobada, pasadas las 24 h de su último mensaje."""
    try:
        bandeja.reabrir_con_plantilla(usuario.negocio_slug, conversacion_id, usuario.id)
    except NoEncontrada:
        raise HTTPException(status_code=404, detail="Conversación no encontrada") from None
    except EstadoIncorrecto:
        raise HTTPException(
            status_code=409,
            detail="Solo se reabre una conversación de WhatsApp que espera a una persona.",
        ) from None
    except VentanaAbierta:
        raise HTTPException(
            status_code=409,
            detail="El cliente escribió hace menos de 24 horas: respóndele directamente.",
        ) from None
    except PlantillaYaEnviada:
        raise HTTPException(
            status_code=409,
            detail="Ya le escribiste con la plantilla. Espera a que el cliente responda.",
        ) from None
    except EnvioFallido as error:
        raise HTTPException(status_code=502, detail=str(error)) from None
    cuentas.registrar(usuario, "conversacion.reabrir", f"conversacion:{conversacion_id}")
    return {"estado": "enviada"}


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


# ---- Información del negocio y métricas (solo administrador) ----


class ServicioVista(BaseModel):
    nombre: str
    precio: str
    descripcion: str


class NegocioVista(BaseModel):
    """Lo editable más lo que se muestra pero no se cambia desde aquí.

    A propósito sin los límites de `NegocioEdicion`: un negocio con datos antiguos que no los
    cumplan debe poder abrirse en el panel para corregirlo, no dar un error.
    """

    slug: str
    rubro: str
    nombre: str
    saludo: str
    sugerencias: list[str]
    info: str
    reglas_extra: str
    duracion_min: int
    servicios: list[ServicioVista]
    horario: dict[str, list[list[str]]]


class NegocioGuardado(BaseModel):
    negocio: NegocioVista
    # Citas vigentes, de hoy en adelante, que quedaron fuera del nuevo horario. No se tocan, pero
    # el administrador debe saberlo para avisarles.
    citas_fuera_de_horario: int


@router.get("/negocio", response_model=NegocioVista)
def ver_negocio(usuario: AdminDep, repo: RepoDep) -> NegocioVista:
    negocio = repo.obtener_negocio(usuario.negocio_slug)
    if negocio is None:
        raise HTTPException(status_code=404, detail="Negocio no encontrado")
    return NegocioVista(**vista(negocio))


@router.put("/negocio", response_model=NegocioGuardado)
def guardar_negocio(
    datos: NegocioEdicion, usuario: AdminDep, repo: RepoDep, cuentas: CuentasDep
) -> NegocioGuardado:
    slug = usuario.negocio_slug
    antes = repo.obtener_negocio(slug)
    if antes is None:
        raise HTTPException(status_code=404, detail="Negocio no encontrado")
    cambios = datos.a_datos()
    detalle = diferencias(antes, cambios)
    if not detalle["campos"]:
        return NegocioGuardado(
            negocio=NegocioVista(**vista(antes)),
            citas_fuera_de_horario=_citas_fuera_de_horario(repo, antes),
        )
    repo.actualizar_negocio(slug, cambios)
    cuentas.registrar(usuario, "negocio.editar", f"negocio:{slug}", detalle)
    despues = repo.obtener_negocio(slug)
    return NegocioGuardado(
        negocio=NegocioVista(**vista(despues)),
        citas_fuera_de_horario=_citas_fuera_de_horario(repo, despues),
    )


def _citas_fuera_de_horario(repo, negocio) -> int:
    hoy = date.today().isoformat()
    return sum(
        1
        for c in repo.agenda(negocio.slug).listar()
        if c.fecha >= hoy and c.hora not in negocio.horas_del_dia(date.fromisoformat(c.fecha))
    )


class CitasResumen(BaseModel):
    proximos_7_dias: int
    por_confirmar: int
    este_mes: int
    canceladas_este_mes: int
    por_dia: list[dict[str, str | int]]


class ConversacionesResumen(BaseModel):
    este_mes: int
    derivadas_este_mes: int
    resueltas_solo_por_el_asistente: int
    en_espera: int


class ResumenOut(BaseModel):
    citas: CitasResumen
    conversaciones: ConversacionesResumen


@router.get("/resumen", response_model=ResumenOut)
def ver_resumen(usuario: AdminDep, repo: RepoDep) -> ResumenOut:
    return ResumenOut(**repo.resumen(usuario.negocio_slug, date.today()))


# ---------- equipo (solo el administrador) ----------


class MiembroOut(BaseModel):
    id: int
    email: str
    nombre: str
    rol: Literal["personal", "admin"]
    activo: bool
    ultimo_acceso: datetime | None
    bloqueado: bool


class NuevoMiembro(BaseModel):
    email: str = Field(max_length=254)
    nombre: str = Field(min_length=1, max_length=120)
    clave: str = Field(min_length=CLAVE_MIN, max_length=CLAVE_MAX)


class EstadoMiembro(BaseModel):
    activo: bool


class ClaveNueva(BaseModel):
    clave: str = Field(min_length=CLAVE_MIN, max_length=CLAVE_MAX)


def _miembro_out(m: Miembro) -> MiembroOut:
    return MiembroOut(**vars(m))


@router.get("/equipo", response_model=list[MiembroOut])
def ver_equipo(usuario: AdminDep, cuentas: CuentasDep) -> list[MiembroOut]:
    return [_miembro_out(m) for m in cuentas.listar_equipo(usuario.negocio_slug)]


@router.post("/equipo", response_model=MiembroOut, status_code=201)
def agregar_al_equipo(datos: NuevoMiembro, usuario: AdminDep, cuentas: CuentasDep) -> MiembroOut:
    try:
        miembro = cuentas.crear_personal(
            usuario.negocio_slug, datos.email, datos.nombre, datos.clave
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    cuentas.registrar(usuario, "equipo.crear", f"usuario:{miembro.id}", {"email": miembro.email})
    return _miembro_out(miembro)


@router.patch("/equipo/{usuario_id}", response_model=MiembroOut)
def activar_o_dar_de_baja(
    usuario_id: int, datos: EstadoMiembro, usuario: AdminDep, cuentas: CuentasDep
) -> MiembroOut:
    miembro = cuentas.cambiar_activo(usuario.negocio_slug, usuario_id, datos.activo)
    if miembro is None:
        raise HTTPException(status_code=404, detail="Persona no encontrada")
    cuentas.registrar(
        usuario,
        "equipo.reactivar" if datos.activo else "equipo.desactivar",
        f"usuario:{usuario_id}",
    )
    return _miembro_out(miembro)


@router.post("/equipo/{usuario_id}/clave", status_code=204)
def restablecer_clave_del_personal(
    usuario_id: int, datos: ClaveNueva, usuario: AdminDep, cuentas: CuentasDep
) -> None:
    try:
        existe = cuentas.restablecer_clave(usuario.negocio_slug, usuario_id, datos.clave)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    if not existe:
        raise HTTPException(status_code=404, detail="Persona no encontrada")
    cuentas.registrar(usuario, "equipo.restablecer_clave", f"usuario:{usuario_id}")
