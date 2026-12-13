"""Negocios (uno por cliente) y su agenda.

Cada negocio se define en un JSON dentro de `backend/data/negocios/` (ejemplos públicos) o de
`backend/data/privado/` (demos de prospectos reales; esa carpeta no se sube a git).
Los JSON son la fuente para sembrar la base de datos (`python -m app.sembrar`); en ejecución
los negocios y las citas se leen de PostgreSQL (ver `app/repositorio.py`).
"""

import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Protocol

DATA = Path(__file__).resolve().parent.parent / "data"
CARPETAS = [DATA / "negocios", DATA / "privado"]


DIAS_SEMANA = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]


@dataclass(frozen=True)
class Servicio:
    nombre: str
    precio: str  # texto libre: "$30", "desde $15", "consultar según peso"
    descripcion: str = ""


@dataclass(frozen=True)
class Negocio:
    slug: str
    nombre: str
    rubro: str
    descripcion_asistente: str
    saludo: str
    sugerencias: list[str]
    info: str
    duracion_min: int
    # weekday (0 = lunes ... 6 = domingo) -> tramos [("09:00", "13:00"), ...]
    horario: dict[int, list[tuple[str, str]]]
    reglas_extra: str = ""
    servicios: tuple[Servicio, ...] = ()

    def ficha(self) -> str:
        """Lo que el asistente sabe del negocio: el texto libre más servicios y horario ya armados.

        Servicios y horario salen de los datos estructurados que edita el dueño, para que lo que
        el asistente diga nunca contradiga lo que hay en el panel.
        """
        partes = [self.info.strip()]
        if self.servicios:
            lineas = [
                f"- {s.nombre}: {s.precio}" + (f" ({s.descripcion})" if s.descripcion else "")
                for s in self.servicios
            ]
            partes.append("Servicios y precios:\n" + "\n".join(lineas))
        horario = []
        for dia, nombre in enumerate(DIAS_SEMANA):
            tramos = self.horario.get(dia, [])
            texto = " y ".join(f"{a} a {b}" for a, b in tramos) if tramos else "cerrado"
            horario.append(f"- {nombre}: {texto}")
        partes.append("Horario de atención:\n" + "\n".join(horario))
        partes.append(f"Duración de cada cita: {self.duracion_min} minutos.")
        return "\n".join(p for p in partes if p)

    def horas_del_dia(self, dia: date) -> list[str]:
        """Todas las horas de inicio posibles ese día (sin descontar las ocupadas)."""
        horas: list[str] = []
        paso = timedelta(minutes=self.duracion_min)
        for abre, cierra in self.horario.get(dia.weekday(), []):
            actual = datetime.strptime(abre, "%H:%M")
            fin = datetime.strptime(cierra, "%H:%M")
            while actual + paso <= fin:
                horas.append(actual.strftime("%H:%M"))
                actual += paso
        return horas

    def publico(self) -> dict:
        return {
            "slug": self.slug,
            "nombre": self.nombre,
            "rubro": self.rubro,
            "saludo": self.saludo,
            "sugerencias": self.sugerencias,
        }


def desde_json(datos: dict) -> Negocio:
    return Negocio(
        slug=datos["slug"],
        nombre=datos["nombre"],
        rubro=datos["rubro"],
        descripcion_asistente=datos["descripcion_asistente"],
        saludo=datos["saludo"],
        sugerencias=datos["sugerencias"],
        info=datos["info"],
        duracion_min=int(datos["duracion_min"]),
        horario={int(d): [(a, b) for a, b in tramos] for d, tramos in datos["horario"].items()},
        reglas_extra=datos.get("reglas_extra", ""),
        servicios=tuple(
            Servicio(s["nombre"], s["precio"], s.get("descripcion", ""))
            for s in datos.get("servicios", [])
        ),
    )


def leer_jsons(carpetas: list[Path] | None = None) -> dict[str, dict]:
    """Lee los JSON de negocios (slug -> datos crudos), validando que cada uno sea correcto."""
    datos_por_slug: dict[str, dict] = {}
    for carpeta in carpetas or CARPETAS:
        if not carpeta.is_dir():
            continue
        for archivo in sorted(carpeta.glob("*.json")):
            datos = json.loads(archivo.read_text(encoding="utf-8"))
            desde_json(datos)  # falla aquí, y no al atender un cliente, si el JSON está mal
            datos_por_slug[datos["slug"]] = datos
    return datos_por_slug


def cargar_negocios(carpetas: list[Path] | None = None) -> dict[str, Negocio]:
    return {slug: desde_json(d) for slug, d in leer_jsons(carpetas).items()}


@dataclass
class Cita:
    nombre: str
    telefono: str
    fecha: str  # AAAA-MM-DD
    hora: str  # HH:MM
    motivo: str
    estado: str = "por_confirmar"  # lo fija el servidor, nunca el asistente
    id: int | None = None


class AgendaPuerto(Protocol):
    """Lo que el agente necesita de una agenda; la cumplen `Agenda` y `AgendaDB`."""

    def horas_libres(self, dia: date, negocio: Negocio) -> list[str]: ...

    def agendar(self, cita: Cita) -> bool: ...


@dataclass
class Agenda:
    """Agenda en memoria, para pruebas."""

    citas: list[Cita] = field(default_factory=list)

    def horas_libres(self, dia: date, negocio: Negocio) -> list[str]:
        ocupadas = {c.hora for c in self.citas if c.fecha == dia.isoformat()}
        return [h for h in negocio.horas_del_dia(dia) if h not in ocupadas]

    def agendar(self, cita: Cita) -> bool:
        if any(c.fecha == cita.fecha and c.hora == cita.hora for c in self.citas):
            return False
        self.citas.append(cita)
        return True
