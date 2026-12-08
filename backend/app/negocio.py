"""Negocios (uno por cliente) y su agenda.

Cada negocio se define en un JSON dentro de `backend/data/negocios/` (ejemplos públicos) o de
`backend/data/privado/` (demos de prospectos reales; esa carpeta no se sube a git).
La agenda vive en memoria por ahora; la siguiente fase la pasa a PostgreSQL.
"""

import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
CARPETAS = [DATA / "negocios", DATA / "privado"]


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


def _desde_json(datos: dict) -> Negocio:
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
    )


def cargar_negocios(carpetas: list[Path] | None = None) -> dict[str, Negocio]:
    negocios: dict[str, Negocio] = {}
    for carpeta in carpetas or CARPETAS:
        if not carpeta.is_dir():
            continue
        for archivo in sorted(carpeta.glob("*.json")):
            negocio = _desde_json(json.loads(archivo.read_text(encoding="utf-8")))
            negocios[negocio.slug] = negocio
    return negocios


@dataclass
class Cita:
    nombre: str
    telefono: str
    fecha: str  # AAAA-MM-DD
    hora: str  # HH:MM
    motivo: str


@dataclass
class Agenda:
    citas: list[Cita] = field(default_factory=list)

    def horas_libres(self, dia: date, negocio: Negocio) -> list[str]:
        ocupadas = {c.hora for c in self.citas if c.fecha == dia.isoformat()}
        return [h for h in negocio.horas_del_dia(dia) if h not in ocupadas]

    def agendar(self, cita: Cita) -> bool:
        if any(c.fecha == cita.fecha and c.hora == cita.hora for c in self.citas):
            return False
        self.citas.append(cita)
        return True
