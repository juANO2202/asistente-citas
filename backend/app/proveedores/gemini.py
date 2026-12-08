from typing import Any

from google import genai
from google.genai import types

from app.proveedores.base import Llamada, Respuesta


class ProveedorGemini:
    nombre = "gemini"

    def __init__(self, api_key: str, modelo: str, max_tokens: int = 1024, cliente: Any = None):
        self.cliente = cliente or genai.Client(api_key=api_key)
        self.modelo = modelo
        self.max_tokens = max_tokens

    def generar(self, sistema, historial, herramientas) -> Respuesta:
        config = types.GenerateContentConfig(
            system_instruction=sistema,
            max_output_tokens=self.max_tokens,
            tools=[
                types.Tool(
                    function_declarations=[
                        types.FunctionDeclaration(
                            name=h["name"],
                            description=h["description"],
                            parameters_json_schema=h["parameters"],
                        )
                        for h in herramientas
                    ]
                )
            ],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        resp = self.cliente.models.generate_content(
            model=self.modelo, contents=self._contenidos(historial), config=config
        )
        contenido = resp.candidates[0].content if resp.candidates else None
        partes = (contenido.parts or []) if contenido else []
        texto = "".join(p.text for p in partes if p.text and not getattr(p, "thought", False))
        llamadas = [
            Llamada(
                id=p.function_call.id or p.function_call.name,
                nombre=p.function_call.name,
                args=dict(p.function_call.args or {}),
            )
            for p in partes
            if p.function_call
        ]
        return Respuesta(texto=texto, llamadas=llamadas, crudo=contenido)

    @staticmethod
    def _contenidos(historial: list[dict[str, Any]]) -> list[types.Content]:
        contenidos: list[types.Content] = []
        for turno in historial:
            if turno["rol"] == "usuario":
                contenidos.append(
                    types.Content(role="user", parts=[types.Part(text=turno["texto"])])
                )
            elif turno["rol"] == "asistente":
                crudo = turno.get("crudo")
                if crudo is not None:
                    contenidos.append(crudo)
                    continue
                partes = [types.Part(text=turno["texto"])] if turno["texto"] else []
                partes += [
                    types.Part.from_function_call(name=c.nombre, args=c.args)
                    for c in turno.get("llamadas", [])
                ]
                contenidos.append(types.Content(role="model", parts=partes))
            else:
                contenidos.append(
                    types.Content(
                        role="user",
                        parts=[
                            types.Part.from_function_response(
                                name=r.nombre, response={"resultado": r.contenido}
                            )
                            for r in turno["resultados"]
                        ],
                    )
                )
        return contenidos
