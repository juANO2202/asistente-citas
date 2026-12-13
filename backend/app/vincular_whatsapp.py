"""Vincula el número de WhatsApp Business de un negocio.

    python -m app.vincular_whatsapp consultorio-demo 123456789012345

El id del número ("Phone number ID") se ve en el panel de WhatsApp de Meta. Es el que llega en
cada aviso, no el número de teléfono.
"""

import sys

from app.db import SessionLocal
from app.repositorio import Repositorio


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    try:
        Repositorio(SessionLocal).vincular_whatsapp(sys.argv[1], sys.argv[2])
    except ValueError as error:
        sys.exit(f"Error: {error}")
    print(f"Listo: el número {sys.argv[2]} atiende por {sys.argv[1]}.")


if __name__ == "__main__":
    main()
