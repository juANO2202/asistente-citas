"""Lo que el administrador puede cambiar de su negocio, con todos los límites en un solo lugar.

Esto entra tal cual al texto que lee el asistente de IA y a la página pública del negocio, así que
cada campo tiene un tope de largo y el horario se valida y normaliza antes de guardarse.
"""

import itertools
import re
from typing import Annotated, Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.negocio import Negocio

HORA = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
MAX_TRAMOS_POR_DIA = 3
Texto80 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


def _minutos(hora: str) -> int:
    h, m = hora.split(":")
    return int(h) * 60 + int(m)


class ServicioIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    nombre: str = Field(min_length=1, max_length=80)
    precio: str = Field(min_length=1, max_length=60)  # "$30", "desde $15", "consultar"
    descripcion: str = Field(default="", max_length=200)


class NegocioEdicion(BaseModel):
    # `extra="forbid"`: el slug, el rubro y la descripción del asistente no se editan desde aquí.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    nombre: str = Field(min_length=1, max_length=120)
    saludo: str = Field(min_length=1, max_length=400)
    sugerencias: list[Texto80] = Field(max_length=5)
    info: str = Field(max_length=2000)  # dirección, formas de pago, avisos...
    reglas_extra: str = Field(max_length=600)  # indicaciones extra para el asistente
    duracion_min: int = Field(ge=10, le=240)
    servicios: list[ServicioIn] = Field(max_length=40)
    # día de la semana ("0" = lunes ... "6") -> tramos [["09:00", "13:00"], ...]; un día sin tramos
    # (o ausente) es un día cerrado.
    horario: dict[str, list[list[str]]]

    @field_validator("horario")
    @classmethod
    def _horario_valido(cls, horario: dict[str, list[list[str]]]) -> dict[str, list[list[str]]]:
        limpio: dict[str, list[list[str]]] = {}
        for dia, tramos in horario.items():
            if dia not in {"0", "1", "2", "3", "4", "5", "6"}:
                raise ValueError(f"Día no válido: {dia}")
            if len(tramos) > MAX_TRAMOS_POR_DIA:
                raise ValueError(f"Máximo {MAX_TRAMOS_POR_DIA} tramos por día")
            ordenados = []
            for tramo in tramos:
                if len(tramo) != 2 or not all(HORA.match(h) for h in tramo):
                    raise ValueError('Cada tramo debe ser ["HH:MM", "HH:MM"]')
                if _minutos(tramo[0]) >= _minutos(tramo[1]):
                    raise ValueError("En cada tramo la apertura debe ser antes del cierre")
                ordenados.append([tramo[0], tramo[1]])
            ordenados.sort()
            for anterior, siguiente in itertools.pairwise(ordenados):
                if _minutos(siguiente[0]) < _minutos(anterior[1]):
                    raise ValueError("Los tramos de un mismo día no pueden superponerse")
            if ordenados:
                limpio[dia] = ordenados
        if not limpio:
            raise ValueError("El negocio debe abrir al menos un día")
        return dict(sorted(limpio.items()))

    @model_validator(mode="after")
    def _coherente(self) -> "NegocioEdicion":
        nombres = [s.nombre.casefold() for s in self.servicios]
        if len(nombres) != len(set(nombres)):
            raise ValueError("Hay servicios con el mismo nombre")
        for tramos in self.horario.values():
            for abre, cierra in tramos:
                if _minutos(cierra) - _minutos(abre) < self.duracion_min:
                    raise ValueError(
                        f"El tramo {abre}-{cierra} es más corto que una cita de {self.duracion_min} min"
                    )
        return self

    def a_datos(self) -> dict[str, Any]:
        return self.model_dump()


def vista(negocio: Negocio) -> dict[str, Any]:
    """El negocio como lo ve el formulario del panel: lo editable, más slug y rubro de solo lectura."""
    return {
        "slug": negocio.slug,
        "rubro": negocio.rubro,
        "nombre": negocio.nombre,
        "saludo": negocio.saludo,
        "sugerencias": list(negocio.sugerencias),
        "info": negocio.info,
        "reglas_extra": negocio.reglas_extra,
        "duracion_min": negocio.duracion_min,
        "servicios": [
            {"nombre": s.nombre, "precio": s.precio, "descripcion": s.descripcion}
            for s in negocio.servicios
        ],
        "horario": {
            str(d): [list(t) for t in tramos] for d, tramos in sorted(negocio.horario.items())
        },
    }


def diferencias(antes: Negocio, despues: dict[str, Any]) -> dict[str, Any]:
    """Qué cambió, para la auditoría: los campos y, aparte, cada precio (quién cambió precios)."""
    previo = vista(antes)
    campos = [c for c in despues if despues[c] != previo[c]]
    detalle: dict[str, Any] = {"campos": campos}
    precios_antes = {s["nombre"]: s["precio"] for s in previo["servicios"]}
    precios_despues = {s["nombre"]: s["precio"] for s in despues["servicios"]}
    cambios = [
        {"servicio": n, "antes": precios_antes.get(n), "despues": p}
        for n, p in precios_despues.items()
        if precios_antes.get(n) != p
    ]
    quitados = [n for n in precios_antes if n not in precios_despues]
    if cambios:
        detalle["precios"] = cambios
    if quitados:
        detalle["servicios_quitados"] = quitados
    return detalle
