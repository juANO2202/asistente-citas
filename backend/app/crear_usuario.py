"""Crea una cuenta del panel. La clave se pide por teclado: no queda en el historial de comandos.

python -m app.crear_usuario --email ana@negocio.com --nombre "Ana Pérez" --rol admin --negocio consultorio-demo
"""

import argparse
import getpass
import sys

from app.cuentas import Cuentas
from app.db import SessionLocal
from app.modelos import ROLES

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--email", required=True)
    parser.add_argument("--nombre", required=True)
    parser.add_argument("--rol", required=True, choices=ROLES)
    parser.add_argument("--negocio", help="slug del negocio (no aplica al superadmin)")
    args = parser.parse_args()

    clave = getpass.getpass("Clave: ")
    if clave != getpass.getpass("Repite la clave: "):
        sys.exit("Las claves no coinciden.")
    try:
        usuario = Cuentas(SessionLocal).crear_usuario(
            args.email, args.nombre, args.rol, clave, args.negocio
        )
    except ValueError as error:
        sys.exit(f"No se creó la cuenta: {error}")
    print(f"Cuenta creada: {usuario.email} ({usuario.rol})")
