from typing import Any

from anthropic import Anthropic

from app.proveedores.base import Llamada, Respuesta


class ProveedorClaude:
    nombre = "claude"

    def __init__(self, api_key: str, modelo: str, max_tokens: int = 1024, cliente: Any = None):
        self.cliente = cliente or Anthropic(api_key=api_key)
        self.modelo = modelo
        self.max_tokens = max_tokens

    def generar(self, sistema, historial, herramientas) -> Respuesta:
        resp = self.cliente.messages.create(
            model=self.modelo,
            max_tokens=self.max_tokens,
            system=sistema,
            tools=[
                {
                    "name": h["name"],
                    "description": h["description"],
                    "input_schema": h["parameters"],
                }
                for h in herramientas
            ],
            messages=self._mensajes(historial),
        )
        texto = "".join(b.text for b in resp.content if b.type == "text")
        llamadas = [
            Llamada(id=b.id, nombre=b.name, args=dict(b.input))
            for b in resp.content
            if b.type == "tool_use"
        ]
        return Respuesta(texto=texto, llamadas=llamadas, crudo=resp.content)

    @staticmethod
    def _mensajes(historial: list[dict[str, Any]]) -> list[dict[str, Any]]:
        mensajes: list[dict[str, Any]] = []
        for turno in historial:
            if turno["rol"] == "usuario":
                mensajes.append({"role": "user", "content": turno["texto"]})
            elif turno["rol"] == "asistente":
                contenido = turno.get("crudo")
                if contenido is None:
                    contenido = [{"type": "text", "text": turno["texto"]}] if turno["texto"] else []
                    contenido += [
                        {"type": "tool_use", "id": c.id, "name": c.nombre, "input": c.args}
                        for c in turno.get("llamadas", [])
                    ]
                mensajes.append({"role": "assistant", "content": contenido})
            else:
                mensajes.append(
                    {
                        "role": "user",
                        "content": [
                            {"type": "tool_result", "tool_use_id": r.id, "content": r.contenido}
                            for r in turno["resultados"]
                        ],
                    }
                )
        return mensajes
