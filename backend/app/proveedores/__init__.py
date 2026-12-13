from app.config import settings
from app.proveedores.base import Proveedor


def obtener_proveedor() -> Proveedor:
    """Elige el proveedor según PROVEEDOR_IA (gemini | claude)."""
    if settings.proveedor_ia == "claude":
        from app.proveedores.claude import ProveedorClaude

        return ProveedorClaude(
            settings.anthropic_api_key, settings.modelo_claude, settings.max_tokens
        )
    if settings.proveedor_ia == "gemini":
        from app.proveedores.gemini import ProveedorGemini

        return ProveedorGemini(settings.gemini_api_key, settings.modelo_gemini, settings.max_tokens)
    raise ValueError(f"PROVEEDOR_IA desconocido: {settings.proveedor_ia!r}")


def crudo_a_json(crudo) -> dict | None:
    """Convierte el turno original de un proveedor a JSON, para guardarlo en la base.

    Solo Gemini lo necesita: sus firmas de razonamiento deben reenviarse intactas. Claude
    reconstruye el turno desde el texto y las llamadas, así que no se guarda nada.
    """
    from google.genai import types

    if isinstance(crudo, types.Content):
        return {
            "proveedor": "gemini",
            "contenido": crudo.model_dump(mode="json", exclude_none=True),
        }
    return None


def crudo_desde_json(dato: dict | None):
    """Inversa de `crudo_a_json`. Solo lo reutiliza el mismo proveedor que lo generó."""
    if dato and dato.get("proveedor") == "gemini" and settings.proveedor_ia == "gemini":
        from google.genai import types

        return types.Content.model_validate(dato["contenido"])
    return None
