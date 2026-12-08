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
