"""Contrato común para los proveedores de IA.

El agente trabaja con un historial neutral; cada proveedor lo traduce a su formato.

Turnos del historial:
- {"rol": "usuario", "texto": str}
- {"rol": "asistente", "texto": str, "llamadas": [Llamada], "crudo": objeto del proveedor | None}
- {"rol": "herramienta", "resultados": [Resultado]}

`crudo` conserva el turno original del proveedor (p. ej. las firmas de razonamiento de
Gemini 3) y solo lo reutiliza el mismo proveedor que lo generó.
"""

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class Llamada:
    id: str
    nombre: str
    args: dict[str, Any]


@dataclass
class Resultado:
    id: str
    nombre: str
    contenido: str


@dataclass
class Respuesta:
    texto: str
    llamadas: list[Llamada] = field(default_factory=list)
    crudo: Any = None


class Proveedor(Protocol):
    nombre: str

    def generar(
        self,
        sistema: str,
        historial: list[dict[str, Any]],
        herramientas: list[dict[str, Any]],
    ) -> Respuesta: ...
