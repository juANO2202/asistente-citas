"""Simula que un cliente escribe por WhatsApp, sin cuenta de Meta (solo en desarrollo).

    python -m app.simular_whatsapp "¿Cuánto cuesta una limpieza?"
    python -m app.simular_whatsapp "Hola" --de 593991234567 --nombre Ana

Manda al backend un aviso firmado igual que el de Meta, con el WHATSAPP_APP_SECRET de backend/.env.
Con WHATSAPP_ENVIO=consola la respuesta aparece en el registro del backend en vez de enviarse.
El id del número es el vinculado con `python -m app.vincular_whatsapp`.
"""

import argparse
import hashlib
import hmac
import json
import sys
import time
from uuid import uuid4

import httpx

from app.config import settings


def construir_aviso(texto: str, de: str, numero_id: str, nombre: str) -> dict:
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "simulado",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "metadata": {"display_phone_number": "0", "phone_number_id": numero_id},
                            "contacts": [{"profile": {"name": nombre}, "wa_id": de}],
                            "messages": [
                                {
                                    "id": f"wamid.simulado.{uuid4().hex}",
                                    "from": de,
                                    "timestamp": str(int(time.time())),
                                    "type": "text",
                                    "text": {"body": texto},
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }


def main() -> None:
    if settings.entorno != "desarrollo":
        sys.exit("Solo se puede simular con ENTORNO=desarrollo.")
    if not settings.whatsapp_app_secret:
        sys.exit("Falta WHATSAPP_APP_SECRET en backend/.env.")
    parser = argparse.ArgumentParser(description="Simula un mensaje de WhatsApp")
    parser.add_argument("texto")
    parser.add_argument("--de", default="593991234567", help="número del cliente (solo dígitos)")
    parser.add_argument("--nombre", default="Cliente de prueba")
    parser.add_argument("--numero", default="109876543210987", help="id del número del negocio")
    parser.add_argument("--url", default="http://localhost:8000")
    datos = parser.parse_args()

    cuerpo = json.dumps(construir_aviso(datos.texto, datos.de, datos.numero, datos.nombre)).encode()
    firma = hmac.new(settings.whatsapp_app_secret.encode(), cuerpo, hashlib.sha256).hexdigest()
    respuesta = httpx.post(
        f"{datos.url}/whatsapp/webhook",
        content=cuerpo,
        headers={"content-type": "application/json", "x-hub-signature-256": f"sha256={firma}"},
        timeout=60,
    )
    print(f"HTTP {respuesta.status_code}: {respuesta.text}")


if __name__ == "__main__":
    main()
