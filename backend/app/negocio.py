"""Datos del negocio y agenda.

Por ahora viven en memoria para validar el agente. En la siguiente fase pasan a
PostgreSQL (un negocio por cliente, con su panel para editarlos).
"""

from dataclasses import dataclass, field

INFO_DEMO = """Consultorio Odontológico Sonrisa (demo)
Dirección: Ambato, sector Huachi.
Horario: lunes a viernes de 09:00 a 17:00. Sábados de 09:00 a 12:00. Domingos cerrado.
Servicios y precios:
- Consulta y revisión: $15
- Limpieza dental: $30
- Blanqueamiento: $90
- Extracción simple: $35
- Ortodoncia (control mensual): $40
Formas de pago: efectivo y transferencia.
Duración de cada cita: 30 minutos."""

HORAS_SEMANA = [f"{h:02d}:{m:02d}" for h in range(9, 17) for m in (0, 30)]
HORAS_SABADO = [f"{h:02d}:{m:02d}" for h in range(9, 12) for m in (0, 30)]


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

    def horas_libres(self, fecha: str, dia_semana: int) -> list[str]:
        """dia_semana: 0 = lunes ... 6 = domingo."""
        if dia_semana == 6:
            return []
        base = HORAS_SABADO if dia_semana == 5 else HORAS_SEMANA
        ocupadas = {c.hora for c in self.citas if c.fecha == fecha}
        return [h for h in base if h not in ocupadas]

    def agendar(self, cita: Cita) -> bool:
        if any(c.fecha == cita.fecha and c.hora == cita.hora for c in self.citas):
            return False
        self.citas.append(cita)
        return True
